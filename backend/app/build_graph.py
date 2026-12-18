import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg2
from collections import defaultdict

load_dotenv()
DB_PASSWORD = os.environ.get('DB_PASSWORD')

def build_graph_pure_python():
    # kết nối database
    try:
        conn = psycopg2.connect(
            dbname='extract_map',
            user='postgres',
            password=DB_PASSWORD,
            host='localhost',
            port='5432'
        )
    except Exception as e:
        print(f'Lỗi kết nối: {e}')
        return None, None

    #lấy tọa độ của tất cả các node
    cursor = conn.cursor()
    cursor.execute("SELECT nodeid, nodelat, nodelon FROM nodes;")
    node_rows = cursor.fetchall()  # Dữ liệu trả về là list of tuples: [(node_id, lat, lon), ...]

    # Xây dựng một dictionary để lưu trữ tọa độ của các node
    node_coordinates = {
        row[0]: (float(row[1]), float(row[2]))
        for row in node_rows
    }

    # truy vấn dữ liệu: Lấy tất cả các node thuộc các way, sắp xếp theo thứ tự 
    query = """
        SELECT wayid, nodeid, ordernode 
        FROM ways_nodes 
        ORDER BY wayid, ordernode ASC;
    """
    
    cursor.execute(query)
    rows = cursor.fetchall() # Dữ liệu trả về là list of tuples: [(way_id, node_id, seq), ...]
    conn.close()

    # XÂY DỰNG ĐỒ THỊ BẰNG PYTHON THUẦN
    # Cấu trúc đồ thị (Danh sách kề): Dictionary chứa key là node_id, 
    # value là 1 list chứa các node kề với nó và thông tin way_id
    # VD: { node_A: [{'neighbor': node_B, 'way_id': 1}, ...], ... }
    
    graph = defaultdict(list)
    
    current_way_id = None
    prev_node_id = None

    for row in rows:
        way_id, node_id, seq_order = row
        
        # Đảm bảo đỉnh luôn tồn tại trong dictionary (ngay cả khi nó chưa có cạnh kề)
        if node_id not in graph:
            graph[node_id] = []

        # Nếu đang xét cùng một way và đã có node trước đó, ta tạo một cạnh (edge)
        if current_way_id == way_id and prev_node_id is not None:
            # Thêm node hiện tại vào danh sách kề của node trước đó
            graph[prev_node_id].append({
                'neighbor': node_id,
                'way_id': way_id
            })
            

            graph[node_id].append({
                'neighbor': prev_node_id,
                'way_id': way_id
            })

        prev_node_id = node_id
        current_way_id = way_id

    print(f"Đã xây dựng đồ thị với {len(graph)} đỉnh.")
    
    # Lấy thử 1 node bất kỳ để xem danh sách kề
    sample_node = list(graph.keys())[0]
    print(f"Các đỉnh kề với node {sample_node}:")
    for edge in graph[sample_node]:
        print(f" - Đi tới node {edge['neighbor']} thông qua way {edge['way_id']}")

    return graph, node_coordinates

if __name__ == '__main__':
    my_graph = build_graph_pure_python()
    