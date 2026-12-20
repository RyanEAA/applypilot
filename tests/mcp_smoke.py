import asyncio,os,sys,tempfile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    with tempfile.TemporaryDirectory() as d:
        env={**os.environ,"APPLYPILOT_HOME":d}
        async with stdio_client(StdioServerParameters(command=sys.executable,args=["-m","applypilot.mcp_server"],env=env)) as (r,w):
            async with ClientSession(r,w) as session:
                await session.initialize()
                tools=await session.list_tools()
                assert {t.name for t in tools.tools}=={"list_applications","get_application","capture_selected_job","prepare_local_resume"}
                result=await session.call_tool("list_applications",{})
                assert not result.isError,result
                print("MCP stdio PASS: initialized, discovered four tools, called list_applications.")
asyncio.run(main())
