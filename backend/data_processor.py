import pandas as pd
import numpy as np
from io import BytesIO
from typing import Dict, List, Tuple, Optional


STATION_COORDS = {
    "人民广场站": (39.9042, 116.4074),
    "市政府站": (39.9087, 116.4078),
    "中心医院站": (39.9120, 116.4120),
    "中山路站": (39.9060, 116.4020),
    "建设大街站": (39.9020, 116.4050),
    "文化公园站": (39.9150, 116.4080),
    "火车站": (39.8980, 116.4150),
    "汽车站": (39.9000, 116.4200),
    "大学城站": (39.9200, 116.3980),
    "科技园站": (39.9180, 116.4180),
    "商贸中心站": (39.9055, 116.4100),
    "体育中心站": (39.9130, 116.3950),
    "东湖公园站": (39.9070, 116.4230),
    "西关站": (39.9010, 116.3970),
    "北岭站": (39.9220, 116.4050),
}


class DataProcessor:
    def __init__(self):
        self.df: Optional[pd.DataFrame] = None
        self.od_matrix: Optional[pd.DataFrame] = None
        self.stations: List[str] = []

    def load_csv(self, file_content: bytes) -> Dict:
        try:
            df = pd.read_csv(BytesIO(file_content))
            df.columns = [c.strip() for c in df.columns]

            required_cols = ["card_id", "swipe_time", "station_name", "route_id"]
            missing = [c for c in required_cols if c not in df.columns]

            if missing:
                return {
                    "success": False,
                    "message": f"缺少必要列: {', '.join(missing)}。需要的列: card_id, swipe_time, station_name, route_id",
                }

            df["swipe_time"] = pd.to_datetime(df["swipe_time"])
            df = df.sort_values(["card_id", "swipe_time"]).reset_index(drop=True)

            self.df = df
            self.stations = sorted(df["station_name"].unique().tolist())
            return {
                "success": True,
                "message": f"数据加载成功，共 {len(df)} 条记录，{len(self.stations)} 个站点",
                "total_records": len(df),
                "total_stations": len(self.stations),
                "stations": self.stations,
                "date_range": {
                    "start": df["swipe_time"].min().strftime("%Y-%m-%d %H:%M:%S"),
                    "end": df["swipe_time"].max().strftime("%Y-%m-%d %H:%M:%S"),
                },
            }
        except Exception as e:
            return {"success": False, "message": f"解析 CSV 失败: {str(e)}"}

    def infer_alightings(self) -> pd.DataFrame:
        if self.df is None:
            raise ValueError("数据未加载")

        df = self.df.copy()
        records = []

        for card_id, group in df.groupby("card_id"):
            group = group.sort_values("swipe_time").reset_index(drop=True)

            for i in range(len(group)):
                board_row = group.iloc[i]

                if i < len(group) - 1:
                    next_row = group.iloc[i + 1]
                    time_diff = (
                        next_row["swipe_time"] - board_row["swipe_time"]
                    ).total_seconds() / 60

                    if 1 <= time_diff <= 180:
                        alight_station = next_row["station_name"]
                        alight_time = next_row["swipe_time"]
                    else:
                        route_stations = [
                            s
                            for s in self.stations
                            if s != board_row["station_name"]
                        ]
                        if route_stations:
                            alight_station = route_stations[
                                np.random.randint(len(route_stations))
                            ]
                        else:
                            continue
                        alight_time = board_row["swipe_time"] + pd.Timedelta(
                            minutes=20
                        )
                else:
                    route_stations = [
                        s for s in self.stations if s != board_row["station_name"]
                    ]
                    if route_stations:
                        alight_station = route_stations[
                            np.random.randint(len(route_stations))
                        ]
                    else:
                        continue
                    alight_time = board_row["swipe_time"] + pd.Timedelta(minutes=20)

                records.append(
                    {
                        "card_id": card_id,
                        "route_id": board_row["route_id"],
                        "board_station": board_row["station_name"],
                        "alight_station": alight_station,
                        "board_time": board_row["swipe_time"],
                        "alight_time": alight_time,
                        "trip_minutes": round(
                            (alight_time - board_row["swipe_time"]).total_seconds()
                            / 60,
                            1,
                        ),
                    }
                )

        return pd.DataFrame(records)

    def compute_od_matrix(self) -> Dict:
        try:
            trips_df = self.infer_alightings()

            stations = self.stations
            od_counts = (
                trips_df.groupby(["board_station", "alight_station"])
                .size()
                .reset_index(name="count")
            )

            od_matrix = pd.DataFrame(
                0, index=stations, columns=stations, dtype=int
            )

            for _, row in od_counts.iterrows():
                if (
                    row["board_station"] in od_matrix.index
                    and row["alight_station"] in od_matrix.columns
                ):
                    od_matrix.loc[row["board_station"], row["alight_station"]] = int(
                        row["count"]
                    )

            self.od_matrix = od_matrix

            board_totals = od_matrix.sum(axis=1).to_dict()
            alight_totals = od_matrix.sum(axis=0).to_dict()

            top_od = od_counts.sort_values("count", ascending=False).head(10)
            top_od_list = [
                {
                    "from": r["board_station"],
                    "to": r["alight_station"],
                    "count": int(r["count"]),
                }
                for _, r in top_od.iterrows()
            ]

            od_records = []
            for from_station in stations:
                for to_station in stations:
                    cnt = int(od_matrix.loc[from_station, to_station])
                    if cnt > 0:
                        od_records.append(
                            {
                                "from": from_station,
                                "to": to_station,
                                "count": cnt,
                            }
                        )

            return {
                "success": True,
                "total_trips": len(trips_df),
                "stations": stations,
                "od_matrix": od_records,
                "board_totals": board_totals,
                "alight_totals": alight_totals,
                "top_od_routes": top_od_list,
                "avg_trip_minutes": round(trips_df["trip_minutes"].mean(), 1),
            }
        except Exception as e:
            return {"success": False, "message": f"计算 OD 矩阵失败: {str(e)}"}

    def get_heatmap_data(self) -> Dict:
        try:
            trips_df = self.infer_alightings()

            board_counts = (
                trips_df.groupby("board_station").size().reset_index(name="count")
            )
            alight_counts = (
                trips_df.groupby("alight_station").size().reset_index(name="count")
            )

            all_stations = set(self.stations) | set(STATION_COORDS.keys())

            heat_points = []
            station_details = []

            for station in all_stations:
                b_cnt = int(
                    board_counts[board_counts["board_station"] == station]["count"].sum()
                )
                a_cnt = int(
                    alight_counts[alight_counts["alight_station"] == station]["count"].sum()
                )
                total = b_cnt + a_cnt

                coords = STATION_COORDS.get(
                    station,
                    (
                        39.9087 + np.random.uniform(-0.02, 0.02),
                        116.4074 + np.random.uniform(-0.02, 0.02),
                    ),
                )

                if total > 0:
                    heat_points.append([coords[0], coords[1], total])

                station_details.append(
                    {
                        "name": station,
                        "lat": coords[0],
                        "lng": coords[1],
                        "boardings": b_cnt,
                        "alightings": a_cnt,
                        "total": total,
                    }
                )

            station_details.sort(key=lambda x: x["total"], reverse=True)

            lines_data = []
            if self.od_matrix is not None:
                for from_idx, from_station in enumerate(self.stations):
                    for to_idx, to_station in enumerate(self.stations):
                        if from_station != to_station:
                            cnt = int(self.od_matrix.iloc[from_idx, to_idx])
                            if cnt > 0:
                                from_coords = STATION_COORDS.get(
                                    from_station,
                                    (39.9087, 116.4074),
                                )
                                to_coords = STATION_COORDS.get(
                                    to_station,
                                    (39.9087, 116.4074),
                                )
                                lines_data.append(
                                    {
                                        "from": from_station,
                                        "to": to_station,
                                        "from_coord": [from_coords[0], from_coords[1]],
                                        "to_coord": [to_coords[0], to_coords[1]],
                                        "count": cnt,
                                    }
                                )

                lines_data.sort(key=lambda x: x["count"], reverse=True)

            return {
                "success": True,
                "heat_points": heat_points,
                "stations": station_details,
                "od_lines": lines_data[:50],
                "center": [39.9087, 116.4074],
            }
        except Exception as e:
            return {"success": False, "message": f"生成热力图数据失败: {str(e)}"}

    def generate_sample_csv(self, num_records: int = 500) -> bytes:
        np.random.seed(42)

        stations = list(STATION_COORDS.keys())
        card_ids = [f"C{1000 + i}" for i in range(150)]
        route_ids = ["M1", "M2", "M3"]

        records = []
        base_time = pd.Timestamp("2024-06-01 06:00:00")

        for i in range(num_records):
            card_id = card_ids[np.random.randint(len(card_ids))]
            station = stations[np.random.randint(len(stations))]
            route_id = route_ids[np.random.randint(len(route_ids))]

            hour_offset = np.random.choice(
                [7, 8, 9, 12, 17, 18, 19, 10, 14, 20],
                p=[0.15, 0.18, 0.12, 0.06, 0.15, 0.12, 0.08, 0.05, 0.05, 0.04],
            )
            minute_offset = np.random.randint(0, 60)
            swipe_time = base_time + pd.Timedelta(
                hours=int(hour_offset)
            ) + pd.Timedelta(minutes=int(minute_offset))

            records.append(
                {
                    "card_id": card_id,
                    "swipe_time": swipe_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "station_name": station,
                    "route_id": route_id,
                }
            )

        df = pd.DataFrame(records)
        df = df.sort_values("swipe_time").reset_index(drop=True)

        output = BytesIO()
        df.to_csv(output, index=False, encoding="utf-8-sig")
        return output.getvalue()


processor = DataProcessor()
