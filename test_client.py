#!/usr/bin/env python3
"""
Test client for the enhanced scrapper service with user_id support
"""
import asyncio
import grpc
from proto.scrapper import scrapper_pb2, scrapper_pb2_grpc

async def test_scraper_with_user_id():
    async with grpc.aio.insecure_channel('localhost:50051') as channel:
        stub = scrapper_pb2_grpc.ScraperStub(channel)
        
        print("Testing scraping with user_id...")
        user_id = "user123"
        url = "https://blunovatech.com"
        
        request = scrapper_pb2.ScrapeRequest(
            url=url,
            request_id=user_id  
        )
        
        try:
            response = await stub.Scrape(request)
            print(f"Scrape Result:")
            print(f"  Success: {response.success}")
            print(f"  Company ID: {response.company_id}")
            print(f"  Error: {response.error}")
            
            if response.success:
                print(f"\nRetrieving company data...")
                get_request = scrapper_pb2.GetCompanyRequest(company_id=response.company_id)
                company_data = await stub.GetCompany(get_request)
                
                print(f"Company Data:")
                print(f"  ID: {company_data.id}")
                print(f"  URL: {company_data.url}")
                print(f"  Name: {company_data.name}")
                print(f"  Description: {company_data.description[:100]}...")
                print(f"  User ID in metadata: {company_data.metadata.get('user_id', 'Not found')}")
                print(f"  Favicon URL: {company_data.metadata.get('favicon_url', 'Not found')}")
                print(f"  Favicon Content Type: {company_data.metadata.get('favicon_content_type', 'Not found')}")
                print(f"  Favicon Size: {company_data.metadata.get('favicon_size', 'Not found')} bytes")
                
        except grpc.RpcError as e:
            print(f"gRPC Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_scraper_with_user_id())