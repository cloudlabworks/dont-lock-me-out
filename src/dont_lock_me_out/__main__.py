import argparse
import os
from pathlib import Path
from .model import Store,data_root
from . import __version__

def main():
    if os.name!='nt':os.umask(0o077)
    p=argparse.ArgumentParser(prog="dont-lock-me-out",description="A private household access and recovery planner.")
    p.add_argument("mode",nargs="?",default="start",choices=["start","mcp"])
    p.add_argument("--version",action="version",version=__version__)
    p.add_argument("--demo",action="store_true",help="Use temporary fictional data only")
    p.add_argument("--no-browser",action="store_true",help="Print the private local link without opening it")
    p.add_argument("--data-dir",type=Path,help="A private local directory for the inventory")
    p.add_argument("--share-labels",action="store_true",help="Allow your MCP host to see nicknames")
    a=p.parse_args()
    try:store=Store(a.data_dir or data_root(),a.demo,a.mode=="mcp")
    except ValueError:raise SystemExit("Inventory unavailable. Start the dashboard first and check your data directory.")
    if a.mode=="mcp":
        from .companion import serve
        serve(store,a.share_labels)
    else:
        from .web import serve
        serve(store,not a.no_browser)
if __name__=="__main__":main()
