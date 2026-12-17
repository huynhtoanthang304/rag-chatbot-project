"""Local demo operations endpoints. Text capture requires an operator key."""
import math
import json
import secrets
from collections import Counter
from statistics import median
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from config.settings import ROOT

router = APIRouter()


def operator(request: Request):
    token = request.app.state.operator_key
    if token:
        actual = request.headers.get("authorization","")
        if not secrets.compare_digest(actual.encode(),("Bearer "+token).encode()):
            raise HTTPException(401,"Cần khóa quản trị")
    elif (not request.client or request.client.host not in {"127.0.0.1","::1","testclient"}
          or request.url.hostname not in {"127.0.0.1","localhost","::1","testserver"}):
        raise HTTPException(403,"Chỉ truy cập cục bộ khi chưa cấu hình khóa quản trị")


class Feedback(BaseModel):
    request_id: str = Field(pattern="^[a-f0-9]{32}$")
    vote: Literal["up","down"]


class Review(BaseModel):
    request_id: str = Field(pattern="^[a-f0-9]{32}$")
    verdict: Literal["pass","fail","pending"]
    note: str = Field(default="",max_length=500)


def percentiles(values):
    if not values:
        return {"n":0,"p50":None,"p95":None}
    data = sorted(values)
    return {"n":len(data),"p50":round(median(data),3),"p95":data[math.ceil(.95*len(data))-1]}


def aggregate(rows):
    calls = [call for r in rows for call in r["calls"]]
    stages = {s:percentiles([r["stages"][s] for r in rows if s in r["stages"]])
              for s in sorted({name for r in rows for name in r["stages"]})}
    return dict(latency=percentiles([r["ms"] for r in rows]),stages=stages,
                cache=Counter(r.get("cache","unknown") for r in rows),
                query_cache=Counter(r["query_cache"] for r in rows if "query_cache" in r),
                calls=Counter(c["stage"] for c in calls),
                prompt=sum(c["prompt"] for c in calls),output=sum(c["output"] for c in calls),
                abstained=sum(r.get("engine")=="abstain" and not r.get("fallback") for r in rows),
                fallback=sum(bool(r.get("fallback")) for r in rows),
                errors=sum(r["status"]=="error" for r in rows),
                votes=Counter(str(r["vote"]) for r in rows if r.get("vote") is not None))


@router.get("/monitor",include_in_schema=False)
def dashboard():
    return FileResponse(ROOT/"frontend"/"monitor.html")


@router.post("/api/feedback")
def feedback(body: Feedback, request: Request):
    if not request.app.state.store.feedback(body.request_id,1 if body.vote=="up" else -1):
        raise HTTPException(404,"Không tìm thấy lượt hỏi")
    return {"saved":True}


@router.post("/api/monitoring/review",dependencies=[Depends(operator)])
def review(body: Review,request: Request):
    if not request.app.state.store.review(body.request_id,body.verdict,body.note.strip()):
        raise HTTPException(404,"Không tìm thấy lượt hỏi")
    return {"saved":True}


@router.get("/api/monitoring")
def monitoring(request: Request,response: Response,limit:int=Query(200,ge=1,le=1000),
               source:Literal["live","old","new"]="live"):
    response.headers["Cache-Control"] = "no-store"
    if source!="live":
        folder = ROOT/"experiments"/"monitoring"
        paths = [folder/f"{source}-{i:02}.json" for i in range(11)]
        if not all(p.is_file() for p in paths):
            raise HTTPException(404,"Chưa có kết quả benchmark")
        rows = [r for p in paths for r in json.loads(p.read_text(encoding="utf8"))][::-1][:limit]
        return dict(metrics=aggregate(rows),traces=rows,capture=False)
    operator(request)
    rows = request.app.state.store.recent(limit)
    if not request.app.state.capture:
        for row in rows:
            row.pop("question",None)
            row.pop("answer",None)
    return dict(metrics=aggregate(rows),traces=rows,capture=request.app.state.capture)
