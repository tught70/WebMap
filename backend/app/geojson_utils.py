def graph_to_geojson(graph, node_coords, lcc_set, include_isolated=False):
    features = []

    for u, edges in graph.items(): # xét các đỉnh

        u_in_lcc = u in lcc_set # xem đỉnh có trong lcc không
        # Nếu không bật chế độ xem đường rác thì bỏ qua các đỉnh nằm ngoài LCC
        if not include_isolated and not u_in_lcc:
            continue

        lat_u, lon_u = node_coords[u]

        for edge in edges:
            v = edge["neighbor"]
            # Đồ thị(vô hướng): chỉ lấy 1 chiều u < v để không vẽ trùng cạnh
            if u >= v:
                continue

            lat_v, lon_v = node_coords[v]
            features.append({
                "type": "Feature", # 1 kiểu khai báo GeoJSON
                "geometry": { # chỗ này để khai báo hình học của đối tượng, dùng cho vẽ bản đồ
                    "type": "LineString",
                    # Chuẩn GeoJSON bắt buộc thứ tự [kinh_độ (lon), vĩ_độ (lat)]
                    "coordinates": [
                        [lon_u, lat_u],
                        [lon_v, lat_v],
                    ],
                },
                "properties": { # chỗ này để khai báo các thuộc tính của đối tượng, không dùng để vẽ bản đồ, dùng làm các việc phụ
                    "way_id": edge["way_id"],
                    "from_node": u,
                    "to_node": v,
                    "in_lcc": u_in_lcc,
                },
            })

    return { # trả về dữ liệu chuẩn GeoJSON để vẽ bản đồ
        "type": "FeatureCollection",
        "features": features,
    }