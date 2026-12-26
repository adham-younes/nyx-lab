import json,urllib.request
from Crypto.Hash import keccak
def k(b):
    h=keccak.new(digest_bits=256);h.update(b);return h.digest()
def sel(s): return k(s.encode())[:4].hex()
def rpc(m,p):
    b=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode()
    r=urllib.request.Request("https://ethereum-rpc.publicnode.com",b,{"content-type":"application/json","user-agent":"curl/8.5.0"})
    return json.loads(urllib.request.urlopen(r,timeout=60).read())
ROUTER="0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
EOA="0x00000000000000000000000000000000deadbeef"
W=lambda n: f"{n:064x}"
EMPTY_ARR=W(0x20)+W(0)                       # bytes[] with zero elements
def dec(err):
    d=err.get("data")
    if not d: return f"revert(no data) {err.get('message','')[:70]}"
    b=bytes.fromhex(d[2:])
    if b[:4].hex()=="08c379a0" and len(b)>=68:
        off=int.from_bytes(b[4:36],"big"); ln=int.from_bytes(b[36:68],"big")
        return repr(b[36+off:36+off+ln].decode(errors="replace"))
    return f"data={d[:100]}"
data=sel("batchExecutor(bytes[])")
inner="f8ddf397"+EMPTY_ARR
n=len(inner)//2
batch=W(0x20)+W(1)+W(0x20)+W(n)+inner.ljust(((n+31)//32)*64,"0")
probes={
 "pause(bytes4[])":sel("pause(bytes4[])")+EMPTY_ARR,
 "unpause(bytes4[])":sel("unpause(bytes4[])")+EMPTY_ARR,
 "addPauseGuardians(address[])":sel("addPauseGuardians(address[])")+EMPTY_ARR,
 "removePauseGuardians(address[])":sel("removePauseGuardians(address[])")+EMPTY_ARR,
 "batchExecutor(bytes[])<empty>":data+EMPTY_ARR,
 "batchExecutor([pause])":data+batch,
 "appointToOwnership(deadbeef)":sel("appointToOwnership(address)")+W(int(EOA,16)),
 "confirmAppointmentToOwnership()":sel("confirmAppointmentToOwnership()"),
 "initialize(bool)":sel("initialize(bool)")+W(0),
 "initialize(bool=true)":sel("initialize(bool)")+W(1),
}
for name,d in probes.items():
    r=rpc("eth_call",[{"from":EOA,"to":ROUTER,"data":"0x"+d},"latest"])
    print(f"{name:32s} " + ("REVERT "+dec(r["error"]) if "error" in r else "RETURN "+r["result"][:70]))
