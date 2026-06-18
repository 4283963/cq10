import sys
import os
import pandas as pd
from io import BytesIO

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from data_processor import DataProcessor, _match_column, COLUMN_ALIASES


def df_to_csv_bytes(df):
    buf = BytesIO()
    df.to_csv(buf, index=False, encoding='utf-8-sig')
    return buf.getvalue()


def test_column_matching():
    print("=" * 60)
    print("测试 1: 列名匹配测试")
    print("=" * 60)

    test_cases = [
        (["CardID", "SwipeTime", "StationName", "RouteID"],
         {"card_id": "CardID", "swipe_time": "SwipeTime", "station_name": "StationName", "route_id": "RouteID"}),
        (["卡号", "刷卡时间", "站点名称", "线路号"],
         {"card_id": "卡号", "swipe_time": "刷卡时间", "station_name": "站点名称", "route_id": "线路号"}),
        (["passenger_id", "交易时间", "start_station", "bus_route"],
         {"card_id": "passenger_id", "swipe_time": "交易时间", "station_name": "start_station", "route_id": "bus_route"}),
        (["card_no", "boarding_time", "boarding_station", "line_id", "alighting_station"],
         {"card_id": "card_no", "swipe_time": "boarding_time", "station_name": "boarding_station",
          "route_id": "line_id", "end_station": "alighting_station"}),
        (["userid", "datetime", "上车站点", "公交线路", "下车站点"],
         {"card_id": "userid", "swipe_time": "datetime", "station_name": "上车站点",
          "route_id": "公交线路", "end_station": "下车站点"}),
    ]

    all_pass = True
    for cols, expected in test_cases:
        print(f"\n输入列: {cols}")
        for logical, expected_col in expected.items():
            matched = _match_column(cols, COLUMN_ALIASES[logical])
            status = "✅" if matched == expected_col else "❌"
            if matched != expected_col:
                all_pass = False
            print(f"  {status} {logical:15s} → {matched} (期望: {expected_col})")

    return all_pass


def test_format_original():
    print("\n" + "=" * 60)
    print("测试 2: 原始格式 (需推断下车站点)")
    print("=" * 60)

    df = pd.DataFrame({
        "card_id": ["C001", "C001", "C002", "C002", "C003"],
        "swipe_time": [
            "2024-06-01 08:00:00",
            "2024-06-01 08:25:00",
            "2024-06-01 08:10:00",
            "2024-06-01 08:35:00",
            "2024-06-01 09:00:00",
        ],
        "station_name": ["人民广场站", "市政府站", "中山路站", "中心医院站", "火车站"],
        "route_id": ["M1", "M1", "M2", "M2", "M1"],
    })

    p = DataProcessor()
    res = p.load_csv(df_to_csv_bytes(df))
    print(f"加载结果: {res['success']} - {res['message']}")
    print(f"has_end_station: {res.get('has_end_station')}")

    if not res["success"]:
        return False

    od = p.compute_od_matrix()
    print(f"OD 矩阵: {od['success']}")
    if od["success"]:
        print(f"  出行人次: {od['total_trips']}")
        print(f"  平均行程: {od['avg_trip_minutes']} 分钟")
        print(f"  TOP 线路数: {len(od['top_od_routes'])}")

    heat = p.get_heatmap_data()
    print(f"热力图: {heat['success']}")
    if heat["success"]:
        print(f"  热力点数: {len(heat['heat_points'])}")
        print(f"  站点数: {len(heat['stations'])}")
        print(f"  OD线路: {len(heat['od_lines'])}")

    return res["success"] and od["success"] and heat["success"]


def test_format_start_end():
    print("\n" + "=" * 60)
    print("测试 3: start_station + end_station 格式 (直接使用)")
    print("=" * 60)

    df = pd.DataFrame({
        "card_id": ["C001", "C002", "C003", "C004", "C005"],
        "swipe_time": [
            "2024-06-01 08:00:00",
            "2024-06-01 08:10:00",
            "2024-06-01 08:20:00",
            "2024-06-01 08:30:00",
            "2024-06-01 08:40:00",
        ],
        "start_station": ["人民广场站", "中山路站", "火车站", "市政府站", "中心医院站"],
        "end_station": ["市政府站", "中心医院站", "汽车站", "人民广场站", "火车站"],
        "route_id": ["M1", "M2", "M1", "M1", "M2"],
    })

    p = DataProcessor()
    res = p.load_csv(df_to_csv_bytes(df))
    print(f"加载结果: {res['success']} - {res['message']}")
    print(f"has_end_station: {res.get('has_end_station')}")

    if not res["success"]:
        return False

    od = p.compute_od_matrix()
    print(f"OD 矩阵: {od['success']}")
    if od["success"]:
        print(f"  出行人次: {od['total_trips']}")
        print(f"  TOP 线路: {od['top_od_routes'][:3]}")

    heat = p.get_heatmap_data()
    print(f"热力图: {heat['success']}")
    if heat["success"]:
        print(f"  热力点数: {len(heat['heat_points'])}")

    return res["success"] and od["success"] and heat["success"]


def test_format_chinese_columns():
    print("\n" + "=" * 60)
    print("测试 4: 全中文列名格式")
    print("=" * 60)

    df = pd.DataFrame({
        "卡号": ["C101", "C102", "C103", "C104"],
        "刷卡时间": [
            "2024-06-01 07:30:00",
            "2024-06-01 07:45:00",
            "2024-06-01 08:00:00",
            "2024-06-01 08:15:00",
        ],
        "上车站点": ["人民广场站", "火车站", "大学城站", "科技园站"],
        "下车站点": ["商贸中心站", "建设大街站", "体育中心站", "文化公园站"],
        "线路": ["M1", "M2", "M3", "M1"],
    })

    p = DataProcessor()
    res = p.load_csv(df_to_csv_bytes(df))
    print(f"加载结果: {res['success']} - {res['message']}")
    print(f"has_end_station: {res.get('has_end_station')}")

    if not res["success"]:
        return False

    od = p.compute_od_matrix()
    print(f"OD 矩阵: {od['success']}, 出行人次: {od.get('total_trips')}")

    heat = p.get_heatmap_data()
    print(f"热力图: {heat['success']}, 热力点数: {len(heat.get('heat_points', []))}")

    return res["success"] and od["success"] and heat["success"]


def test_format_no_route():
    print("\n" + "=" * 60)
    print("测试 5: 缺少 route_id 列 (自动补默认值)")
    print("=" * 60)

    df = pd.DataFrame({
        "card_id": ["C201", "C201", "C202", "C202"],
        "swipe_time": [
            "2024-06-01 08:00:00",
            "2024-06-01 08:30:00",
            "2024-06-01 09:00:00",
            "2024-06-01 09:40:00",
        ],
        "station_name": ["人民广场站", "市政府站", "火车站", "汽车站"],
    })

    p = DataProcessor()
    res = p.load_csv(df_to_csv_bytes(df))
    print(f"加载结果: {res['success']} - {res['message']}")
    print(f"检测到的列: {res.get('columns_detected')}")

    if not res["success"]:
        return False

    od = p.compute_od_matrix()
    print(f"OD 矩阵: {od['success']}, 出行人次: {od.get('total_trips')}")

    return res["success"] and od["success"]


def test_format_mixed_case():
    print("\n" + "=" * 60)
    print("测试 6: 大小写混用 + 空格的列名")
    print("=" * 60)

    df = pd.DataFrame({
        "Card ID ": ["C301", "C302", "C303"],
        " Swipe Time ": [
            "2024-06-01 08:00:00",
            "2024-06-01 08:10:00",
            "2024-06-01 08:20:00",
        ],
        "Station Name": ["人民广场站", "市政府站", "中心医院站"],
        "End Station": ["市政府站", "中心医院站", "人民广场站"],
        "Route": ["M1", "M2", "M1"],
    })

    p = DataProcessor()
    res = p.load_csv(df_to_csv_bytes(df))
    print(f"加载结果: {res['success']} - {res['message']}")
    print(f"has_end_station: {res.get('has_end_station')}")

    if not res["success"]:
        return False

    od = p.compute_od_matrix()
    print(f"OD 矩阵: {od['success']}, 出行人次: {od.get('total_trips')}")

    return res["success"] and od["success"]


def test_empty_data():
    print("\n" + "=" * 60)
    print("测试 7: 空数据和异常数据处理")
    print("=" * 60)

    df = pd.DataFrame({
        "card_id": ["C401", "C402", "C403"],
        "swipe_time": ["invalid", "2024-06-01 08:00:00", "2024-06-01 08:10:00"],
        "station_name": ["人民广场站", "", "  "],
        "end_station": ["市政府站", "nan", "人民广场站"],
    })

    p = DataProcessor()
    res = p.load_csv(df_to_csv_bytes(df))
    print(f"加载结果: {res['success']} - {res['message']}")

    if res["success"]:
        od = p.compute_od_matrix()
        print(f"OD 矩阵: {od['success']} - {od.get('message', '')}")

    return True


def test_large_dataset():
    print("\n" + "=" * 60)
    print("测试 8: 大数据量 (10000 条记录)")
    print("=" * 60)

    p = DataProcessor()
    csv_data = p.generate_sample_csv(10000)
    print(f"生成数据: {len(csv_data)} 字节")

    res = p.load_csv(csv_data)
    print(f"加载结果: {res['success']} - {res['message']}")

    if not res["success"]:
        return False

    od = p.compute_od_matrix()
    print(f"OD 矩阵: {od['success']}, 出行人次: {od.get('total_trips')}")

    heat = p.get_heatmap_data()
    print(f"热力图: {heat['success']}, OD线路: {len(heat.get('od_lines', []))}")

    return res["success"] and od["success"] and heat["success"]


def run_all_tests():
    results = []

    try:
        results.append(("列名匹配", test_column_matching()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("列名匹配", False))

    try:
        results.append(("原始格式(推断)", test_format_original()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("原始格式(推断)", False))

    try:
        results.append(("start_end格式", test_format_start_end()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("start_end格式", False))

    try:
        results.append(("中文列名", test_format_chinese_columns()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("中文列名", False))

    try:
        results.append(("缺少route列", test_format_no_route()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("缺少route列", False))

    try:
        results.append(("大小写+空格", test_format_mixed_case()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("大小写+空格", False))

    try:
        results.append(("空/异常数据", test_empty_data()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("空/异常数据", False))

    try:
        results.append(("大数据量", test_large_dataset()))
    except Exception as e:
        print(f"异常: {e}")
        results.append(("大数据量", False))

    print("\n" + "=" * 60)
    print("测试汇总")
    print("=" * 60)
    passed = 0
    for name, ok in results:
        status = "✅ 通过" if ok else "❌ 失败"
        print(f"  {status} - {name}")
        if ok:
            passed += 1

    print(f"\n总计: {passed}/{len(results)} 测试通过")

    if passed == len(results):
        print("\n🎉 所有测试通过!")
        return True
    else:
        print(f"\n⚠️  {len(results) - passed} 个测试失败")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
