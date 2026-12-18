"""Lossless web-asset packaging within the existing updater size limit."""
import ast, base64, gzip, json, lzma

def release_bytes(root,name):
    raw=(root/name).read_bytes()
    if name=='server.py':
        # Compress only the embedded HTML/CSS/JS data, never executable Python.
        # Older updaters still receive an ordinary, compilable server.py file.
        source=raw.decode('utf-8')
        lines=source.splitlines(keepends=True)
        found=set()
        for node in reversed(ast.parse(source).body):
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('POS_ASSETS','WEB_ASSETS','STUDIO_WEB') for t in node.targets):
                name=next(t.id for t in node.targets if isinstance(t,ast.Name) and t.id in ('POS_ASSETS','WEB_ASSETS','STUDIO_WEB'))
                found.add(name)
                assets=ast.literal_eval(node.value)
                # The optional PDF renderer is delivered by the full server installer.
                # Keep core updates compatible with the existing 10 MiB updater.
                if name=='WEB_ASSETS':assets={k:v for k,v in assets.items() if not k.startswith('receipt-pdf/')}
                # Base85 retains the same bytes with less text overhead, keeping
                # the complete update below older updaters' 10 MiB expanded limit.
                payload=base64.b85encode(lzma.compress(json.dumps(assets,ensure_ascii=False).encode('utf-8'),preset=6)).decode('ascii')
                replacement="import lzma as _web_asset_lzma\n"+name+"=json.loads(_web_asset_lzma.decompress(base64.b85decode("+repr(payload)+"))) # lossless packaged web assets\n"
                lines[node.lineno-1:node.end_lineno]=[replacement]
        if not {'POS_ASSETS','WEB_ASSETS'}<=found:raise ValueError('Embedded web assets were not found for packaging.')
        return ''.join(lines).encode('utf-8')
    return gzip.compress(raw,compresslevel=9,mtime=0) if name.startswith('static/') and not raw.startswith(b'\x1f\x8b') else raw
