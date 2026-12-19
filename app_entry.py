"""Entrypoint for the bundled macOS service and isolated PDF workers."""
import sys, os
from pathlib import Path

def main():
    if len(sys.argv)>1 and sys.argv[1]=='--reader':
        import reader,json
        try:print(json.dumps(reader.cli(sys.argv[2:])))
        except Exception as e:print(json.dumps(dict(error=str(e)[:100])))
        return
    if len(sys.argv)>1 and sys.argv[1]=='--test-exports':
        import publishing,server,traceback
        for k in publishing.OFFICE:
            try:print(k,len(publishing.export(server.record('rag'),k)))
            except Exception:traceback.print_exc()
        return
    import server
    server.main()

if __name__=='__main__':main()
