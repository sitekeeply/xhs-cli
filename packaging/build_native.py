from pathlib import Path
import argparse, json, os, shutil, subprocess, sys, tempfile

root=Path(__file__).resolve().parents[1]
dist=root/'dist'
ver=(root/'VERSION').read_text().strip()
ap=argparse.ArgumentParser();ap.add_argument('--target',required=True)
target=ap.parse_args().target
system=target.split('-')[0]
ext='.exe' if system=='windows' else ''
entries={'xhs-cli':'xhs.py','xhs-mcp':'mcp_server.py'}
if system=='windows': entries['xhs-cli-gui']='xhs_gui.py'
dist.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='xhs-cli-build-') as work:
    work=Path(work)
    stage=work/f'xhs-cli-v{ver}-{target}'
    stage.mkdir()
    env=dict(os.environ,PLAYWRIGHT_BROWSERS_PATH=str(work/'browser'),XHS_PROFILE=str(work/'empty-profile'))
    subprocess.run([sys.executable,'-m','playwright','install','--only-shell','chromium'],env=env,check=True)
    shutil.copytree(next((work/'browser').glob('chromium_headless_shell-*')),stage/'chromium',symlinks=system!='windows')
    icon=root/'packaging/xhs-cli.ico'
    for name,src in entries.items():
        flags=['--noconsole','--icon',str(icon)] if name.endswith('-gui') else []
        # Re-extracting a one-file runtime at every macOS launch can exceed
        # the daemon startup deadline. Keep each executable's libraries beside it.
        mac = system == 'macos'
        output_dir = work/'bundles' if mac else stage
        layout = ['--onedir','--contents-directory','_'+name] if mac else ['--onefile']
        if name == 'xhs-cli':
            flags.extend(['--collect-all','playwright'])
        subprocess.run([sys.executable,'-m','PyInstaller',*layout,'--noconfirm','--name',name,
                        '--distpath',str(output_dir),'--workpath',str(work/name),'--specpath',str(work),
                        '--add-data',str(root/'VERSION')+':.',*flags,str(root/src)],check=True)
        if mac:
            for item in (output_dir/name).iterdir():
                item.rename(stage/item.name)
    exe=stage/('xhs-cli'+ext)
    if system=='windows':
        with exe.open('rb') as f:
            assert f.read(2)==b'MZ'
            f.seek(60)
            f.seek(int.from_bytes(f.read(4),'little'))
            assert f.read(4)==b'PE\0\0'
    else:
        desc=subprocess.check_output(['file',str(exe)],text=True)
        assert ('ELF' if system=='linux' else 'Mach-O') in desc
    smoke_env=dict(env,PATH=str(stage),PYTHONHOME=str(work/'no-python'))
    smoke_env.pop('PLAYWRIGHT_BROWSERS_PATH',None)
    for key in ('XHS_BROWSER','XHS_BROWSER_EXE','HTTPS_PROXY','https_proxy'):
        smoke_env.pop(key,None)
    subprocess.run([exe,'--help'],env=smoke_env,check=True,timeout=60)
    subprocess.run([exe,'--version'],env=smoke_env,check=True,timeout=60)
    subprocess.run([exe,'self-test'],env=smoke_env,check=True,timeout=120)
    response=subprocess.check_output([stage/('xhs-mcp'+ext)],input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',env=smoke_env,encoding="utf-8",timeout=60)
    assert all(name in response for name in ('xhs_search','xhs_read','xhs_profile','xhs_messages','xhs_post','xhs_reply_comment','xhs_reply_message'))
    preview=subprocess.check_output([exe,'post','--title','test','--content','offline'],env=smoke_env,text=True,timeout=60)
    assert json.loads(preview)['status']=='preview'
    rpc = {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"xhs_reply_message",
           "arguments":{"conversation_id":"test","content":"中文预览"}}}
    response=subprocess.check_output([stage/('xhs-mcp'+ext)],input=json.dumps(rpc,ensure_ascii=False)+'\n',
                                     env=smoke_env,encoding="utf-8",timeout=60)
    message=json.loads(json.loads(response)['result']['content'][0]['text'])
    assert message['status']=='preview' and message['content']=='中文预览'
    for name in ('README.md','README.zh-CN.md'):
        shutil.copy2(root/name,stage/name)
    output=dist/stage.name
    if system=='windows':
        shutil.copy2(icon,stage/icon.name)
        shutil.copy2(root/'packaging/install.ps1',stage/'install.ps1')
        check=work/'installed'
        subprocess.run(['pwsh','-NoProfile','-File',stage/'install.ps1','-Bin',check,'-NoPath','-ShortcutDirectory',work],check=True)
        assert (work/'xhs-cli.lnk').is_file()
        for name in ('xhs-cli-gui.exe','xhs-cli.ico'):
            assert (check/name).is_file()
        e=dict(env,PATH=str(check)+os.pathsep+env['PATH'])
        for cmd in (['cmd.exe','/d','/c','xhs-cli --version'],['pwsh','-NoProfile','-Command','xhs-cli --version']):
            assert subprocess.check_output(cmd,cwd=work,env=e,text=True,timeout=60).strip()==f'xhs-cli {ver}'
        shutil.make_archive(str(output),'zip',stage.parent,stage.name)
        from build_msi import build_msi
        msi=dist/f'xhs-cli-{ver}-x64.msi'
        build_msi(stage,ver,work,msi)
    else:
        subprocess.run(['tar','-czf',str(output)+'.tar.gz','-C',work,stage.name],check=True)
    if system=='linux':
        pkg=work/'deb'
        (pkg/'DEBIAN').mkdir(parents=True)
        (pkg/'opt').mkdir()
        shutil.copytree(stage,pkg/'opt/xhs-cli',symlinks=True)
        bin=pkg/'usr/bin';bin.mkdir(parents=True)
        for name in entries:(bin/name).symlink_to('/opt/xhs-cli/'+name)
        (pkg/'DEBIAN/control').write_text(f'Package: xhs-cli\nVersion: {ver}\nArchitecture: amd64\nDepends: libc6, libnss3, libatk1.0-0, libatk-bridge2.0-0, libx11-6, libxcomposite1, libxdamage1, libxext6, libxfixes3, libxrandr2, libgbm1, libpango-1.0-0, libcairo2, libasound2\nMaintainer: sitekeeply\nDescription: Xiaohongshu CLI and MCP server\n')
        subprocess.run(['dpkg-deb','-Zgzip','-z3','--build','--root-owner-group',pkg,dist/f'xhs-cli_{ver}_amd64.deb'],check=True)
