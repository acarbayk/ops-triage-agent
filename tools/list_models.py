"""Write the model ids a NVIDIA NIM endpoint serves to a file (ids only; usage: list_models.py <needle> <outfile>)."""
import os, sys
from openai import OpenAI

client = OpenAI(base_url=os.environ.get("TRIAGE_BASE_URL", "https://integrate.api.nvidia.com/v1"),
                api_key=os.environ["NVIDIA_API_KEY"])
needle = (sys.argv[1] if len(sys.argv) > 1 else "").lower()
out = sys.argv[2]
ids = [m for m in sorted(x.id for x in client.models.list().data) if needle in m.lower()]
open(out, "w", encoding="utf-8").write(chr(10).join(ids) + chr(10))
