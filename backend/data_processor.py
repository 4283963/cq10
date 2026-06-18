import pandas as pd
import numpy as np
from io import BytesIO
from typing import Dict, List, Optional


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


COLUMN_ALIASES = {
    "card_id": [
        "card_id", "cardid", "card_no", "cardno", "卡号", "一卡通号",
        "乘客ID", "passenger_id", "passengerid", "user_id", "userid",
        "card id", "card no", "passenger id", "user id", "乘客id",
    ],
    "swipe_time": [
        "swipe_time", "swipetime", "time", "刷卡时间", "交易时间",
        "board_time", "boarding_time", "上车时间", "datetime", "date_time",
        "swipe time", "board time", "boarding time", "date time",
    ],
    "station_name": [
        "station_name", "stationname", "station", "站点", "站点名称",
        "stop_name", "stopname", "stop", "boarding_station", "board_station",
        "上车站点", "start_station", "origin_station",
        "station name", "stop name", "boarding station", "board station",
        "start station", "origin station",
    ],
    "end_station": [
        "end_station", "endstation", "alight_station", "alighting_station",
        "下车站点", "destination", "dest_station", "下车站点",
        "end station", "alight station", "alighting station", "dest station",
    ],
    "route_id": [
        "route_id", "routeid", "route", "线路", "线路号", "line", "line_id",
        "bus_route", "公交线路",
        "route id", "line id", "bus route",
    ],
}


def _normalize_col_name(name: str) -> str:
    return (
        name.strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace(".", "_")
    )


def _match_column(df_columns: List[str], alias_list: List[str]) -> Optional[str]:
    normalized_to_original = {
        _normalize_col_name(c): c for c in df_columns
    }
    normalized_aliases = [_normalize_col_name(a) for a in alias_list]

    for alias_norm, original_alias in zip(normalized_aliases, alias_list):
        if alias_norm in normalized_to_original:
            return normalized_to_original[alias_norm]

    for orig_col in df_columns:
        col_norm = _normalize_col_name(orig_col)
        for alias_norm in normalized_aliases:
            if alias_norm in col_norm or col_norm in alias_norm:
                return orig_col

    return None


class DataProcessor:
    def __init__(self):
        self.df: Optional[pd.DataFrame] = None
        self.od_matrix: Optional[pd.DataFrame] = None
        self.stations: List[str] = []
        self.col_map: Dict[str, str] = {}
        self.has_end_station: bool = False

    def load_csv(self, file_content: bytes) -> Dict:
        try:
            df = pd.read_csv(BytesIO(file_content))
            df.columns = [c.strip() for c in df.columns]

            col_map = {}
            for logical_name, aliases in COLUMN_ALIASES.items():
                matched = _match_column(list(df.columns), aliases)
                if matched:
                    col_map[logical_name] = matched

            required_base = ["card_id", "swipe_time", "station_name"]
            missing = [c for c in required_base if c not in col_map]
            if missing:
                alias_hints = {
                    "card_id": "card_id / 卡号 / passenger_id",
                    "swipe_time": "swipe_time / 刷卡时间 / time",
                    "station_name": "station_name / 站点 / start_station",
                }
                missing_detail = [
                    f"{m} (可识别: {alias_hints.get(m, m)})" for m in missing
                ]
                return {
                    "success": False,
                    "message": f"缺少必要列: {', '.join(missing_detail)}。当前列: {', '.join(df.columns)}",
                }

            self.has_end_station = "end_station" in col_map

            if "route_id" not in col_map:
                df["_route_default"] = "M1"
                col_map["route_id"] = "_route_default"

            df[col_map["swipe_time"]] = pd.to_datetime(
                df[col_map["swipe_time"]], errors="coerce"
            )
            valid_time_mask = df[col_map["swipe_time"]].notna()
            if not valid_time_mask.all():
                df = df[valid_time_mask].copy()
                if len(df) == 0:
                    return {
                        "success": False,
                        "message": "时间列格式无法解析，请检查日期格式",
                    }

            df = df.sort_values(
                [col_map["card_id"], col_map["swipe_time"]]
            ).reset_index(drop=True)

            self.df = df
            self.col_map = col_map

            if self.has_end_station:
                all_stations = set()
                all_stations.update(
                    df[col_map["station_name"]].astype(str).unique().tolist()
                )
                all_stations.update(
                    df[col_map["end_station"]].astype(str).unique().tolist()
                )
                self.stations = sorted([s for s in all_stations if s and str(s) != "nan"])
            else:
                self.stations = sorted(
                    df[col_map["station_name"]].astype(str).unique().tolist()
                )

            return {
                "success": True,
                "message": f"数据加载成功，共 {len(df)} 条记录，{len(self.stations)} 个站点。"
                + (
                    "已检测到下车站点列，将直接使用。"
                    if self.has_end_station
                    else "未检测到下车站点列，将通过刷卡记录推断。"
                ),
                "total_records": len(df),
                "total_stations": len(self.stations),
                "stations": self.stations,
                "date_range": {
                    "start": df[col_map["swipe_time"]].min().strftime("%Y-%m-%d %H:%M:%S"),
                    "end": df[col_map["swipe_time"]].max().strftime("%Y-%m-%d %H:%M:%S"),
                },
                "columns_detected": {
                    k: df.columns.get_loc(v) if v in df.columns else -1
                    for k, v in col_map.items()
                    if v != "_route_default"
                },
                "has_end_station": self.has_end_station,
            }
        except Exception as e:
            return {"success": False, "message": f"解析 CSV 失败: {str(e)}"}

    def _get_col(self, logical_name: str) -> str:
        if logical_name not in self.col_map:
            raise KeyError(f"未定义的列: {logical_name}")
        return self.col_map[logical_name]

    def _build_trips_direct(self) -> pd.DataFrame:
        df = self.df.copy()
        col_board = self._get_col("station_name")
        col_alight = self._get_col("end_station")
        col_time = self._get_col("swipe_time")
        col_card = self._get_col("card_id")
        col_route = self._get_col("route_id")

        records = []
        for _, row in df.iterrows():
            board_station = str(row[col_board])
            alight_station = str(row[col_alight])

            if (
                not board_station
                or not alight_station
                or board_station == "nan"
                or alight_station == "nan"
            ):
                continue

            board_time = row[col_time]
            alight_time = board_time + pd.Timedelta(minutes=20)
            trip_minutes = 20.0

            records.append(
                {
                    "card_id": str(row[col_card]),
                    "route_id": str(row[col_route]),
                    "board_station": board_station,
                    "alight_station": alight_station,
                    "board_time": board_time,
                    "alight_time": alight_time,
                    "trip_minutes": trip_minutes,
                }
            )

        return pd.DataFrame(records)

    def _build_trips_inferred(self) -> pd.DataFrame:
        df = self.df.copy()
        col_station = self._get_col("station_name")
        col_time = self._get_col("swipe_time")
        col_card = self._get_col("card_id")
        col_route = self._get_col("route_id")

        records = []

        for card_id, group in df.groupby(col_card):
            group = group.sort_values(col_time).reset_index(drop=True)

            for i in range(len(group)):
                board_row = group.iloc[i]
                board_station = str(board_row[col_station])
                board_time = board_row[col_time]

                alight_station = None
                alight_time = None

                if i < len(group) - 1:
                    next_row = group.iloc[i + 1]
                    time_diff = (
                        next_row[col_time] - board_time
                    ).total_seconds() / 60

                    if 1 <= time_diff <= 180:
                        alight_station = str(next_row[col_station])
                        alight_time = next_row[col_time]

                if alight_station is None:
                    route_stations = [
                        s for s in self.stations if s != board_station
                    ]
                    if not route_stations:
                        continue
                    alight_station = route_stations[
                        np.random.randint(len(route_stations))
                    ]
                    alight_time = board_time + pd.Timedelta(minutes=20)

                trip_minutes = round(
                    (alight_time - board_time).total_seconds() / 60, 1
                )

                records.append(
                    {
                        "card_id": str(card_id),
                        "route_id": str(board_row[col_route]),
                        "board_station": board_station,
                        "alight_station": alight_station,
                        "board_time": board_time,
                        "alight_time": alight_time,
                        "trip_minutes": trip_minutes,
                    }
                )

        return pd.DataFrame(records)

    def infer_alightings(self) -> pd.DataFrame:
        if self.df is None:
            raise ValueError("数据未加载")

        if self.has_end_station:
            return self._build_trips_direct()
        else:
            return self._build_trips_inferred()

    def compute_od_matrix(self) -> Dict:
        try:
            trips_df = self.infer_alightings()

            if len(trips_df) == 0:
                return {
                    "success": False,
                    "message": "未能构建有效的出行记录，请检查数据",
                }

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
                from_s = row["board_station"]
                to_s = row["alight_station"]
                if from_s in od_matrix.index and to_s in od_matrix.columns:
                    od_matrix.loc[from_s, to_s] = int(row["count"])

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

            avg_minutes = float(trips_df["trip_minutes"].mean())
            if np.isnan(avg_minutes):
                avg_minutes = 0.0

            return {
                "success": True,
                "total_trips": len(trips_df),
                "stations": stations,
                "od_matrix": od_records,
                "board_totals": board_totals,
                "alight_totals": alight_totals,
                "top_od_routes": top_od_list,
                "avg_trip_minutes": round(avg_minutes, 1),
            }
        except Exception as e:
            return {"success": False, "message": f"计算 OD 矩阵失败: {str(e)}"}

    def get_heatmap_data(
        self,
        start_hour: Optional[int] = None,
        end_hour: Optional[int] = None,
    ) -> Dict:
        try:
            trips_df = self.infer_alightings()

            time_filtered = False
            if (
                start_hour is not None
                and end_hour is not None
                and len(trips_df) > 0
            ):
                hours = trips_df["board_time"].dt.hour
                if start_hour <= end_hour:
                    mask = (hours >= start_hour) & (hours <= end_hour)
                else:
                    mask = (hours >= start_hour) | (hours <= end_hour)
                trips_df = trips_df[mask].copy()
                time_filtered = True

            if len(trips_df) == 0:
                return {
                    "success": True,
                    "heat_points": [],
                    "stations": [],
                    "od_lines": [],
                    "center": [39.9087, 116.4074],
                    "time_range": {
                        "start_hour": start_hour,
                        "end_hour": end_hour,
                        "filtered": time_filtered,
                    },
                    "filtered_trips": 0,
                    "message": "该时段内无客流数据",
                }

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
                b_mask = board_counts["board_station"] == station
                b_cnt = int(board_counts.loc[b_mask, "count"].sum())

                a_mask = alight_counts["alight_station"] == station
                a_cnt = int(alight_counts.loc[a_mask, "count"].sum())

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

            od_counts = (
                trips_df.groupby(["board_station", "alight_station"])
                .size()
                .reset_index(name="count")
                .sort_values("count", ascending=False)
            )

            lines_data = []
            for _, row in od_counts.iterrows():
                from_station = row["board_station"]
                to_station = row["alight_station"]
                cnt = int(row["count"])
                if from_station == to_station:
                    continue
                from_coords = STATION_COORDS.get(
                    from_station, (39.9087, 116.4074)
                )
                to_coords = STATION_COORDS.get(
                    to_station, (39.9087, 116.4074)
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

            return {
                "success": True,
                "heat_points": heat_points,
                "stations": station_details,
                "od_lines": lines_data[:50],
                "center": [39.9087, 116.4074],
                "time_range": {
                    "start_hour": start_hour,
                    "end_hour": end_hour,
                    "filtered": time_filtered,
                },
                "filtered_trips": len(trips_df),
            }
        except Exception as e:
            return {"success": False, "message": f"生成热力图数据失败: {str(e)}"}

    def generate_sample_csv(self, num_records: int = 500) -> bytes:
        np.random.seed(42)

        stations = list(STATION_COORDS.keys())
        card_ids = [f"C{1000 + i}" for i in range(150)]
        route_ids = ["M1", "M2", "M3"]

        records = []
        base_time = pd.Timestamp("2024-06-01 00:00:00")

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
