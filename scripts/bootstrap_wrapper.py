"""Fetch the exact official Gradle wrapper JAR; verify published SHA-256 before use."""
import hashlib, urllib.request, pathlib, os
root=pathlib.Path(__file__).resolve().parents[1];p=root/'gradle/wrapper/gradle-wrapper.jar'
sha='498495120a03b9a6ab5d155f5de3c8f0d986a449153702fb80fc80e134484f17'
if p.exists():
    if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise SystemExit('Existing Gradle wrapper checksum mismatch; remove it and retry.')
else:
    url='https://raw.githubusercontent.com/gradle/gradle/v8.9.0/gradle/wrapper/gradle-wrapper.jar'
    with urllib.request.urlopen(url,timeout=60) as f: b=f.read(1024*1024)
    if hashlib.sha256(b).hexdigest()!=sha:raise SystemExit('Downloaded wrapper checksum mismatch')
    t=p.with_suffix('.tmp');t.write_bytes(b);os.replace(t,p)
