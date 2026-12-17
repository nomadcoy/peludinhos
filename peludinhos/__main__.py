from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Peludinhos — pôquer chinês open source")
    parser.add_argument("--host", default="0.0.0.0", help="interface (0.0.0.0 libera pra rede local)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true", help="recarrega ao editar (desenvolvimento)")
    args = parser.parse_args()
    print(f"Peludinhos no ar em http://localhost:{args.port}")
    uvicorn.run("peludinhos.server:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
