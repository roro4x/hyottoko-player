import asyncio,json
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
ROOT=Path(__file__).resolve().parents[1]
async def main():
 params=StdioServerParameters(command=str(ROOT/'.venv-freecad-mcp/bin/freecad-mcp'),args=['--only-text-feedback'])
 async with stdio_client(params) as (read,write):
  async with ClientSession(read,write) as s:
   info=await s.initialize()
   ts=await s.list_tools()
   print('TOOLS',len(ts.tools))
   status=await s.call_tool('get_rpc_status',{})
   print('STATUS',status)
   result=await s.call_tool('list_documents',{})
   print('MODEL',result)
   if result.is_error: raise RuntimeError('Model creation failed')
asyncio.run(main())
