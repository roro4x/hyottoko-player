"""Execute a project script through the installed FreeCAD MCP GUI dispatcher."""
import asyncio,sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
ROOT=Path(__file__).resolve().parents[1]
async def main():
    source=Path(sys.argv[1]).resolve()
    if not source.is_relative_to(ROOT):raise ValueError('Script must be inside project')
    params=StdioServerParameters(command=str(ROOT/'.venv-freecad-mcp/bin/freecad-mcp'),args=['--only-text-feedback'])
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            code="__file__ = "+repr(str(source))+"\n"+source.read_text()
            result=await session.call_tool('execute_code',dict(code=code,include_screenshot=False,timeout=120))
            for c in result.content:
                if c.type=='text':print(c.text)
            if result.is_error:raise RuntimeError('FreeCAD script failed')
asyncio.run(main())
