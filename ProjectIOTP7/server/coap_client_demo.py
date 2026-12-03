# coap_client_demo.py — Uji Resource Discovery, GET CON/NON, PUT Aktuator, & Observe RFC 7641
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB
#
# Penggunaan:
#   python3 coap_client_demo.py --host coap-server --mode discover
#   python3 coap_client_demo.py --host coap-server --mode get
#   python3 coap_client_demo.py --host coap-server --mode put --payload ON
#   python3 coap_client_demo.py --host coap-server --mode observe
#   python3 coap_client_demo.py --host coap-server --mode battery
#   python3 coap_client_demo.py --host coap-server --mode battery_put --payload '{"low_batt_v":3.5}'

import argparse
import asyncio
import json

import aiocoap


async def mode_discover(ctx: aiocoap.Context, host: str, port: int):
    """Eksperimen 1a — Resource Discovery GET /.well-known/core"""
    uri = f"coap://{host}:{port}/.well-known/core"
    print(f"[DISCOVER] GET {uri}")
    resp = await ctx.request(
        aiocoap.Message(code=aiocoap.GET, uri=uri)
    ).response
    print(f"[DISCOVER] Code  : {resp.code}")
    print(f"[DISCOVER] Payload:\n{resp.payload.decode()}\n")
    print(
        "Makna atribut (RFC 6690 & RFC 7252):\n"
        "  obs    → resource mendukung CoAP Observe (RFC 7641)\n"
        "  ct=50  → Content-Format 50 = application/json\n"
        "  rt     → Resource Type (identitas semantik resource)\n"
    )


async def mode_get(ctx: aiocoap.Context, host: str, port: int, confirmable: bool):
    """Eksperimen 1b — GET /sensor/water dengan CON atau NON"""
    mtype = aiocoap.CON if confirmable else aiocoap.NON
    uri = f"coap://{host}:{port}/sensor/water"
    label = "CON" if confirmable else "NON"
    print(f"[GET-{label}] {uri}")
    resp = await ctx.request(
        aiocoap.Message(code=aiocoap.GET, uri=uri, mtype=mtype)
    ).response
    print(f"[GET-{label}] Code   : {resp.code}")
    data = json.loads(resp.payload)
    print(f"[GET-{label}] Data   : {json.dumps(data, indent=2)}\n")


async def mode_put(ctx: aiocoap.Context, host: str, port: int, payload: str):
    """Eksperimen 1c — PUT /actuator/siren"""
    uri = f"coap://{host}:{port}/actuator/siren"
    print(f"[PUT] {uri}  payload='{payload}'")
    resp = await ctx.request(
        aiocoap.Message(
            code=aiocoap.PUT,
            uri=uri,
            payload=payload.encode(),
            content_format=50,
        )
    ).response
    print(f"[PUT] Code    : {resp.code}")
    print(f"[PUT] Response: {resp.payload.decode()}\n")


async def mode_observe(ctx: aiocoap.Context, host: str, port: int):
    """Eksperimen 1d — Observe /sensor/water (RFC 7641)"""
    uri = f"coap://{host}:{port}/sensor/water"
    print(f"[OBS] Subscribe ke {uri}")
    print("[OBS] Tekan Ctrl+C untuk berhenti.\n")

    pr = ctx.request(
        aiocoap.Message(code=aiocoap.GET, uri=uri, observe=0)
    )
    first = await pr.response
    print(f"[OBS INIT] obs={first.opt.observe}  {first.payload.decode()}")

    async for msg in pr.observation:
        data = json.loads(msg.payload)
        print(
            f"[OBS PUSH] obs={msg.opt.observe}  "
            f"seq={data.get('seq')}  water_cm={data.get('water_cm')}"
        )


async def mode_battery(ctx: aiocoap.Context, host: str, port: int):
    """Eksperimen C6 — GET /sensor/battery"""
    uri = f"coap://{host}:{port}/sensor/battery"
    print(f"[BATTERY GET] {uri}")
    resp = await ctx.request(
        aiocoap.Message(code=aiocoap.GET, uri=uri)
    ).response
    print(f"[BATTERY] Code   : {resp.code}")
    print(f"[BATTERY] Data   : {resp.payload.decode()}\n")


async def mode_battery_put(ctx: aiocoap.Context, host: str, port: int, payload: str):
    """Eksperimen C6 — PUT /sensor/battery (ubah ambang low_batt_v)"""
    uri = f"coap://{host}:{port}/sensor/battery"
    print(f"[BATTERY PUT] {uri}  payload={payload}")
    resp = await ctx.request(
        aiocoap.Message(
            code=aiocoap.PUT,
            uri=uri,
            payload=payload.encode(),
            content_format=50,
        )
    ).response
    print(f"[BATTERY PUT] Code    : {resp.code}")
    print(f"[BATTERY PUT] Response: {resp.payload.decode()}\n")


async def demo(args):
    ctx = await aiocoap.Context.create_client_context()
    host, port = args.host, args.port

    try:
        if args.mode == "discover":
            await mode_discover(ctx, host, port)
        elif args.mode == "get":
            await mode_get(ctx, host, port, confirmable=True)
            await mode_get(ctx, host, port, confirmable=False)
        elif args.mode == "put":
            await mode_put(ctx, host, port, args.payload or "ON")
        elif args.mode == "observe":
            await mode_observe(ctx, host, port)
        elif args.mode == "battery":
            await mode_battery(ctx, host, port)
        elif args.mode == "battery_put":
            await mode_battery_put(ctx, host, port, args.payload or '{"low_batt_v":3.5}')
        else:
            print(f"Mode tidak dikenal: {args.mode}")
    except KeyboardInterrupt:
        print("\n[OBS] Dihentikan oleh pengguna.")
    finally:
        await ctx.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Demo klien CoAP Lab-5 UNIB")
    parser.add_argument("--host", default="127.0.0.1", help="Host CoAP server")
    parser.add_argument("--port", type=int, default=5683, help="Port UDP (default 5683)")
    parser.add_argument(
        "--mode",
        choices=["discover", "get", "put", "observe", "battery", "battery_put"],
        default="discover",
        help="Mode operasi klien",
    )
    parser.add_argument("--payload", default=None, help="Payload untuk PUT")
    args = parser.parse_args()
    asyncio.run(demo(args))
