from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.build_graph import build_graph_pure_python
from app.find_lcc import lcc
from app.geojson_utils import graph_to_geojson


@asynccontextmanager #bọc hàm lifespan(app: FastAPI), dùng để khởi tạo và nạp data từ PostgreSQL vào RAM khi server FastAPI khởi động, và giải phóng tài nguyên khi server tắt
async def lifespan(app: FastAPI):
    print("Đang nạp đồ thị từ PostgreSQL vào RAM...")
    graph, node_coords = build_graph_pure_python()

    if not graph or not node_coords: #nếu không nạp được dữ liệu từ PostgreSQL, raise RuntimeError
        raise RuntimeError("Không thể nạp dữ liệu đồ thị từ PostgreSQL.")

    lcc_set = lcc(graph)

    active_coords = [node_coords[n] for n in lcc_set if n in node_coords]
    #tính tọa độ trung tâm để căn bản đồ, nếu không có đỉnh nào thì default là tọa độ thủ đô Hà Nội
    center_lat = (
        sum(c[0] for c in active_coords) / len(active_coords)
        if active_coords
        else 21.0285
    )
    center_lon = (
        sum(c[1] for c in active_coords) / len(active_coords)
        if active_coords
        else 105.8542
    )

    app.state.graph = graph
    app.state.node_coords = node_coords
    app.state.lcc_set = lcc_set
    app.state.center = {"lat": center_lat, "lon": center_lon}
    print(f"Sẵn sàng! Tổng đỉnh: {len(graph)} | Đỉnh trong LCC: {len(lcc_set)}")
    yield
    print("Đang tắt server FastAPI...")


app = FastAPI(title="WebMap Graph API (2-Way Network)", lifespan=lifespan) #khởi tạo FastAPI app

app.add_middleware(
    CORSMiddleware, #cho phép truy cập từ các nguồn khác nhau (Cross-Origin Resource Sharing)
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], #địa chỉ frontend gọi api
    allow_credentials=True,
    allow_methods=["*"], #cho phép tất cả các phương thức HTTP (GET, POST, PUT, DELETE, ...)
    allow_headers=["*"], #cho phép tất cả các header HTTP
)


@app.get("/api/stats") #đăng kí endpoint route /api/stats
def get_stats():
    total_nodes = len(app.state.graph)
    lcc_nodes = len(app.state.lcc_set)
    return {
        "total_nodes": total_nodes, #trả về tổng số đỉnh trong đồ thị
        "lcc_nodes": lcc_nodes, #trả về số đỉnh trong thành phần liên thông lớn nhất (LCC)
        "isolated_nodes": total_nodes - lcc_nodes, #trả về số đỉnh rác (không thuộc LCC)
        "center": app.state.center, #trả về tọa độ trung tâm của các đỉnh trong LCC, dùng để căn bản đồ
    }


@app.get("/api/graph/lcc") #đăng kí endpoint route /api/graph/lcc
def get_lcc_geojson(
    include_isolated: bool = Query( #cho phép người dùng chọn có lấy thêm các đoạn đường rác nằm ngoài LCC hay không
        False,
        description="Bật true nếu muốn lấy thêm các đoạn đường rác nằm ngoài LCC",
    )
):
    return graph_to_geojson(
        graph=app.state.graph,
        node_coords=app.state.node_coords,
        lcc_set=app.state.lcc_set,
        include_isolated=include_isolated,
    )


@app.get("/api/node/nearest") #đăng kí endpoint route /api/node/nearest
def get_nearest_node(lat: float, lon: float): #tìm đỉnh gần nhất với tọa độ (lat, lon) được truyền vào
    graph = app.state.graph
    node_coords = app.state.node_coords
    lcc_set = app.state.lcc_set

    nearest_id = None
    min_dist_sq = float("inf")

    for node_id in graph:
        if node_id not in node_coords:
            continue
        n_lat, n_lon = node_coords[node_id]
        dist_sq = (n_lat - lat) ** 2 + (n_lon - lon) ** 2 #bình phương khoảng cách euclid 2 node
        if dist_sq < min_dist_sq:
            min_dist_sq = dist_sq
            nearest_id = node_id

    if nearest_id is None: #nếu không tìm thấy đỉnh nào gần với tọa độ (lat, lon), raise lỗi 404
        raise HTTPException(status_code=404, detail="Không tìm thấy đỉnh phù hợp")

    n_lat, n_lon = node_coords[nearest_id]
    neighbors = graph.get(nearest_id, [])

    return {
        "node_id": nearest_id,
        "lat": n_lat,
        "lon": n_lon,
        "in_lcc": nearest_id in lcc_set,
        "degree": len(neighbors),
        "way_ids": list({edge["way_id"] for edge in neighbors}),
    }