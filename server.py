import os
import asyncio
import grpc
from concurrent import futures

from proto.scrapper import scrapper_pb2, scrapper_pb2_grpc

from scrapper import fetch_html_and_icon, extract_text
from db import upsert_company, get_db, get_company_by_id, get_companies_by_user_id
from playwright.async_api import async_playwright
from bson import ObjectId
import json
from datetime import datetime
import uvloop

asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())

MONGO_COLL = os.getenv("MONGO_COLL", "companies")

class ScraperServicer(scrapper_pb2_grpc.ScraperServicer):
    async def Scrape(self, request, context):
        url = request.url
        user_id = request.request_id if request.request_id else None
        
        try:
            async with async_playwright() as playwright:
                html, favicon_data, favicon_url = await fetch_html_and_icon(playwright, url)
                extracted = extract_text(html, user_id=user_id, favicon_data=favicon_data, favicon_url=favicon_url)
                
                doc = {
                    "url": url,
                    "name": extracted["title"],
                    "description": extracted["meta_description"],
                    "summary": extracted["summary"],
                    "raw_text": extracted["raw_text"],
                    "metadata": extracted["metadata"],
                    "scraped_at": datetime.utcnow().isoformat() + "Z",
                }
                
                # Store favicon data if available
                if favicon_data:
                    doc["favicon"] = favicon_data
                if favicon_url:
                    doc["favicon_url"] = favicon_url
                
                if user_id:
                    doc["user_id"] = user_id
                
                query = {"url": url}
                if user_id:
                    # If user_id is provided, make the query more specific to allow same URL for different users
                    query["user_id"] = user_id
                
                company_id = await upsert_company(query, doc)
                
                return scrapper_pb2.ScrapeResponse(
                    success=True,
                    company_id=company_id,
                    error=""
                )
        except Exception as e:
            return scrapper_pb2.ScrapeResponse(
                success=False,
                company_id="",
                error=str(e)
            )

    async def GetCompany(self, request, context):
        cid = request.company_id
        from motor.motor_asyncio import AsyncIOMotorClient
        db = get_db()
        try:
            oid = ObjectId(cid)
        except Exception:
            doc = await db[MONGO_COLL].find_one({"url": cid})
        else:
            doc = await db[MONGO_COLL].find_one({"_id": oid})
        if not doc:
            return scrapper_pb2.CompanyData(id="", url="", name="", description="", summary="", raw_text="", last_updated="")
        
        metadata = {}
        for k, v in (doc.get("metadata") or {}).items():
            metadata[k] = str(v)
        
        if doc.get("user_id"):
            metadata["user_id"] = str(doc.get("user_id"))
        
        return scrapper_pb2.CompanyData(
            id=str(doc.get("_id")),
            url=doc.get("url", ""),
            name=doc.get("name", ""),
            description=doc.get("description", ""),
            summary=doc.get("summary", ""),
            raw_text=doc.get("raw_text", ""),
            last_updated=doc.get("scraped_at", ""),
            metadata=metadata
        )

async def serve() -> None:
    server = grpc.aio.server()
    scrapper_pb2_grpc.add_ScraperServicer_to_server(ScraperServicer(), server)
    listen_addr = "[::]:50051"
    server.add_insecure_port(listen_addr)
    print(f"gRPC server listening on {listen_addr}")
    await server.start()
    await server.wait_for_termination()

if __name__ == "__main__":
    asyncio.run(serve())
