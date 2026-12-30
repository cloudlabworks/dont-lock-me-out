import asyncio
import importlib.util
import sys
import unittest

@unittest.skipUnless(importlib.util.find_spec("mcp"), "Optional MCP extra is not installed")
class MCPChecks(unittest.TestCase):
    def test_stdio(self):
        asyncio.run(self.check())
    async def check(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        p=StdioServerParameters(command=sys.executable,args=['-m','dont_lock_me_out','mcp','--demo'])
        async with stdio_client(p) as (r,w),ClientSession(r,w) as s:
            await s.initialize()
            tools=(await s.list_tools()).tools
            self.assertEqual({x.name for x in tools},{'estate_summary','next_actions','recovery_impact'})
            for t in tools:
                self.assertTrue(t.annotations.read_only_hint)
                result=await s.call_tool(t.name,{})
                self.assertFalse(result.is_error)
                self.assertNotIn('Main inbox',str(result))
                if t.name=='estate_summary':self.assertEqual(result.structured_content['total'],8)
