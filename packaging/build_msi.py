"""Generate an MSI from the verified x64 staging tree using WiX 3.14."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

NS = "http://schemas.microsoft.com/wix/2006/wi"
ET.register_namespace("", NS)

def node(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{NS}}}{tag}", attrs)

def make_source(stage, version, output):
    root = ET.Element(f"{{{NS}}}Wix")
    product = node(root, "Product", Id="*", Name="xhs-cli", Language="1033",
                   Version=version, Manufacturer="sitekeeply",
                   UpgradeCode="49E90441-FFA5-4F1C-9BD3-D4B67C6F31B1")
    node(product, "Package", InstallerVersion="500", Compressed="yes", InstallScope="perMachine")
    node(product, "MajorUpgrade", DowngradeErrorMessage="A newer version of xhs-cli is already installed.")
    node(product, "MediaTemplate", EmbedCab="yes")
    target = node(product, "Directory", Id="TARGETDIR", Name="SourceDir")
    node(target, "Directory", Id="DesktopFolder")
    pf = node(target, "Directory", Id="ProgramFiles64Folder")
    dest = node(pf, "Directory", Id="INSTALLDIR", Name="xhs-cli")
    refs = []
    def emit(path, directory):
        for entry in sorted(path.iterdir()):
            rel = entry.relative_to(stage).as_posix()
            suffix = hashlib.sha256(rel.encode()).hexdigest()[:24]
            if entry.is_dir():
                emit(entry, node(directory, "Directory", Id="D"+suffix, Name=entry.name))
                continue
            cid = "C"+suffix
            refs.append(cid)
            component = node(directory, "Component", Id=cid, Win64="yes", Guid="*")
            file = node(component, "File", Id="F"+suffix, Source=str(entry.resolve()), KeyPath="yes")
            if rel == "xhs-cli.exe":
                node(component, "Environment", Id="XhsPath", Name="PATH", Action="set", Part="last",
                     Value="[INSTALLDIR]", System="yes", Permanent="no")
            if rel == "xhs-cli-gui.exe":
                node(file, "Shortcut", Id="XhsDesktop", Directory="DesktopFolder", Name="xhs-cli",
                     WorkingDirectory="INSTALLDIR", Advertise="yes")
    emit(stage, dest)
    feature = node(product, "Feature", Id="Main", Title="xhs-cli", Level="1")
    for cid in refs:
        node(feature, "ComponentRef", Id=cid)
    ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)

def build_msi(stage, version, work, output):
    def wix(name):
        local = shutil.which(name)
        if local:
            return local
        home = os.environ.get("WIX")
        if not home:
            raise RuntimeError("WiX 3.14 binaries are required for the Windows MSI")
        return str(Path(home) / "bin" / (name+".exe"))
    source, obj = work/"xhs-cli.wxs", work/"xhs-cli.wixobj"
    make_source(stage, version, source)
    subprocess.run([wix("candle"), "-nologo", "-arch", "x64", "-out", obj, source], check=True)
    subprocess.run([wix("light"), "-nologo", "-spdb", "-out", output, obj], check=True)
    extract = work/"msi-extracted"
    subprocess.run(["msiexec.exe", "/a", output, "/qn", f"TARGETDIR={extract}"], check=True)
    native_cli, = extract.rglob("xhs-cli.exe")
    for name in ("xhs-cli-gui.exe","xhs-mcp.exe","xhs-cli.ico"):
        if not native_cli.with_name(name).is_file():
            raise RuntimeError("Missing MSI payload: "+name)
    if not (native_cli.parent/"chromium").is_dir():
        raise RuntimeError("Missing bundled Chromium in MSI")
    return native_cli
