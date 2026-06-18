from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import Response
from data_processor import processor
from typing import Dict

router = APIRouter()


@router.post("/upload")
async def upload_csv(file: UploadFile = File(...)) -> Dict:
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="只支持 CSV 文件格式")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="上传的文件为空")

    result = processor.load_csv(content)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message", "数据加载失败"))

    return result


@router.get("/od-matrix")
async def get_od_matrix() -> Dict:
    if processor.df is None:
        raise HTTPException(
            status_code=400,
            detail="请先上传 CSV 数据文件",
        )

    result = processor.compute_od_matrix()
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("message", "计算失败"))

    return result


@router.get("/heatmap")
async def get_heatmap() -> Dict:
    if processor.df is None:
        raise HTTPException(
            status_code=400,
            detail="请先上传 CSV 数据文件",
        )

    if processor.od_matrix is None:
        processor.compute_od_matrix()

    result = processor.get_heatmap_data()
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("message", "生成数据失败"))

    return result


@router.get("/sample-data")
async def get_sample_data() -> Response:
    content = processor.generate_sample_csv(500)
    return Response(
        content=content,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=sample_bus_data.csv",
        },
    )
