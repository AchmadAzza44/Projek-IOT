#!/usr/bin/env python3
"""
CoAP Client Demo untuk Lab-5 Minggu 7
- Resource Discovery (/.well-known/core)
- GET CON/NON
- PUT /actuator/siren
- Observe (RFC 7641)
- Battery GET/PUT (C6)
"""

import asyncio
import argparse
import json
import aiocoap
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("CoAP-Client")


async def discover_resources(host: str, port: int = 5683):
    """Resource Discovery via GET /.well-known/core"""
    ctx = await aiocoap.Context.create_client_context()
    
    try:
        request = aiocoap.Message(
            code=aiocoap.GET,
            uri=f"coap://{host}:{port}/.well-known/core",
            accept=40
        )
        
        logger.info(f"[DISCOVER] GET coap://{host}:{port}/.well-known/core")
        response = await asyncio.wait_for(ctx.request(request).response, timeout=5.0)
        
        print("\n" + "="*60)
        print("RESOURCE DISCOVERY (RFC 6690)")
        print("="*60)
        print(f"Status: {response.code}")
        print(f"\nPayload:\n{response.payload.decode('utf-8')}")
        print("="*60 + "\n")
        
        # Parse dan tampilkan atribut
        payload = response.payload.decode('utf-8')
        print("\n[ANALISIS ATRIBUT RFC 6690]")
        print("-" * 40)
        for item in payload.split(','):
            item = item.strip()
            if '</' in item:
                path = item.split('>')[0].replace('<', '')
                attrs = item.split(';')[1:] if ';' in item else []
                print(f"\nResource: {path}")
                for attr in attrs:
                    attr = attr.strip()
                    if attr.startswith('obs'):
                        print(f"  - obs       : Observable (RFC 7641)")
                    elif attr.startswith('ct'):
                        val = attr.split('=')[1] if '=' in attr else ''
                        print(f"  - ct={val}   : Content-Format (50=JSON)")
                    elif attr.startswith('rt'):
                        val = attr.split('=')[1].strip('"') if '=' in attr else ''
                        print(f"  - rt={val}  : Resource Type")
                    elif attr.startswith('title'):
                        val = attr.split('=')[1].strip('"') if '=' in attr else ''
                        print(f"  - title={val}")
        
        return response.payload.decode('utf-8')
        
    except Exception as e:
        logger.error(f"Discovery failed: {e}")
    finally:
        await ctx.shutdown()


async def get_sensor(host: str, port: int = 5683, confirmable: bool = True):
    """GET sensor/water dengan CON atau NON"""
    ctx = await aiocoap.Context.create_client_context()
    
    mtype = aiocoap.CON if confirmable else aiocoap.NON
    type_name = "CON" if confirmable else "NON"
    
    try:
        request = aiocoap.Message(
            code=aiocoap.GET,
            uri=f"coap://{host}:{port}/sensor/water",
            mtype=mtype,
            accept=50
        )
        
        logger.info(f"[GET-{type_name}] sensor/water")
        response = await asyncio.wait_for(ctx.request(request).response, timeout=5.0)
        
        print(f"\n[GET-{type_name}] Response:")
        print(f"  Code: {response.code}")
        print(f"  Payload: {response.payload.decode('utf-8')}")
        
        return response
        
    except Exception as e:
        logger.error(f"GET failed: {e}")
    finally:
        await ctx.shutdown()


async def put_siren(host: str, port: int = 5683, state: str = "ON"):
    """PUT /actuator/siren untuk mengubah state"""
    ctx = await aiocoap.Context.create_client_context()
    
    try:
        payload = json.dumps({"siren": state}).encode('utf-8')
        request = aiocoap.Message(
            code=aiocoap.PUT,
            uri=f"coap://{host}:{port}/actuator/siren",
            payload=payload,
            content_format=50
        )
        
        logger.info(f"[PUT] /actuator/siren -> {state}")
        response = await asyncio.wait_for(ctx.request(request).response, timeout=5.0)
        
        print(f"\n[PUT] Response:")
        print(f"  Code: {response.code}")
        print(f"  Payload: {response.payload.decode('utf-8')}")
        
        return response
        
    except Exception as e:
        logger.error(f"PUT failed: {e}")
    finally:
        await ctx.shutdown()


async def observe_sensor(host: str, port: int = 5683, duration: int = 30):
    """Observe sensor/water (RFC 7641)"""
    ctx = await aiocoap.Context.create_client_context()
    
    try:
        request = aiocoap.Message(
            code=aiocoap.GET,
            uri=f"coap://{host}:{port}/sensor/water",
            observe=0,
            accept=50
        )
        
        logger.info(f"[OBSERVE] Registering to /sensor/water for {duration}s...")
        print(f"\n[OBSERVE] Menunggu notifikasi (Ctrl+C untuk stop)...\n")
        
        observation = ctx.request(request)
        
        count = 0
        start_time = asyncio.get_event_loop().time()
        
        async for response in observation.observation:
            count += 1
            elapsed = asyncio.get_event_loop().time() - start_time
            
            data = json.loads(response.payload.decode('utf-8'))
            print(f"[OBS PUSH #{count}] t+{elapsed:.1f}s: water_cm={data.get('water_cm', 'N/A')} cm, seq={data.get('seq', 'N/A')}")
            
            if elapsed >= duration:
                break
        
        observation.observation.cancel()
        logger.info(f"[OBSERVE] Selesai. Total {count} notifikasi diterima.")
        
    except KeyboardInterrupt:
        print("\n[OBSERVE] Dihentikan oleh user")
    except Exception as e:
        logger.error(f"Observe failed: {e}")
    finally:
        await ctx.shutdown()


async def get_battery(host: str, port: int = 5683):
    """GET sensor/battery (C6)"""
    ctx = await aiocoap.Context.create_client_context()
    
    try:
        request = aiocoap.Message(
            code=aiocoap.GET,
            uri=f"coap://{host}:{port}/sensor/battery",
            accept=50
        )
        
        logger.info(f"[GET] sensor/battery")
        response = await asyncio.wait_for(ctx.request(request).response, timeout=5.0)
        
        print(f"\n[BATTERY] Response:")
        print(f"  Code: {response.code}")
        print(f"  Payload: {response.payload.decode('utf-8')}")
        
        return response
        
    except Exception as e:
        logger.error(f"GET battery failed: {e}")
    finally:
        await ctx.shutdown()


async def put_battery_threshold(host: str, port: int = 5683, threshold: float = 3.3):
    """PUT sensor/battery threshold (C6)"""
    ctx = await aiocoap.Context.create_client_context()
    
    try:
        payload = json.dumps({"low_batt_v": threshold}).encode('utf-8')
        request = aiocoap.Message(
            code=aiocoap.PUT,
            uri=f"coap://{host}:{port}/sensor/battery",
            payload=payload,
            content_format=50
        )
        
        logger.info(f"[PUT] /sensor/battery threshold -> {threshold}V")
        response = await asyncio.wait_for(ctx.request(request).response, timeout=5.0)
        
        print(f"\n[BATTERY PUT] Response:")
        print(f"  Code: {response.code}")
        print(f"  Payload: {response.payload.decode('utf-8')}")
        
        return response
        
    except Exception as e:
        logger.error(f"PUT battery failed: {e}")
    finally:
        await ctx.shutdown()


async def main():
    parser = argparse.ArgumentParser(description="CoAP Client Demo - Lab 5")
    parser.add_argument("--host", default="localhost", help="CoAP server host")
    parser.add_argument("--port", type=int, default=5683, help="CoAP server port")
    parser.add_argument("--mode", choices=["discover", "get", "get-non", "put", "observe", "battery", "battery-put"],
                        required=True, help="Operation mode")
    parser.add_argument("--payload", default="ON", help="Payload for PUT (ON/OFF)")
    parser.add_argument("--threshold", type=float, default=3.3, help="Battery threshold voltage")
    parser.add_argument("--duration", type=int, default=30, help="Observe duration in seconds")
    
    args = parser.parse_args()
    
    if args.mode == "discover":
        await discover_resources(args.host, args.port)
    elif args.mode == "get":
        await get_sensor(args.host, args.port, confirmable=True)
    elif args.mode == "get-non":
        await get_sensor(args.host, args.port, confirmable=False)
    elif args.mode == "put":
        await put_siren(args.host, args.port, args.payload)
    elif args.mode == "observe":
        await observe_sensor(args.host, args.port, args.duration)
    elif args.mode == "battery":
        await get_battery(args.host, args.port)
    elif args.mode == "battery-put":
        await put_battery_threshold(args.host, args.port, args.threshold)


if __name__ == "__main__":
    asyncio.run(main())
