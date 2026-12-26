import json,urllib.request
from Crypto.Hash import keccak
def k(b):
    h=keccak.new(digest_bits=256);h.update(b);return h.digest()
def sel(s): return k(s.encode())[:4].hex()
def rpc(m,p):
    b=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode()
    r=urllib.request.Request("https://ethereum-rpc.publicnode.com",b,{"content-type":"application/json","user-agent":"curl/8.5.0"})
    return json.loads(urllib.request.urlopen(r,timeout=60).read())
ROUTER="0x16d104009964e694761C0bf09d7Be49B7E3C26fd"; EOA="0x00000000000000000000000000000000deadbeef"
W=lambda n: f"{n:064x}"
STETH="0xae7ab96520de3a18e5e111b5eaab095312d7fe84"
RI="(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
ST="(address,address,uint256,uint256,uint256,%s)"%RI
LEG="(address,uint256,uint256,uint256,%s)"%RI
def dec(err):
    d=err.get("data")
    if not d: return f"revert(no data) {err.get('message','')[:70]}"
    b=bytes.fromhex(d[2:])
    if b[:4].hex()=="08c379a0" and len(b)>=68:
        off=int.from_bytes(b[4:36],"big"); ln=int.from_bytes(b[36:68],"big")
        return repr(b[36+off:36+off+ln].decode(errors="replace"))
    return f"data={d[:100]}"
def call(data):
    r=rpc("eth_call",[{"from":EOA,"to":ROUTER,"data":"0x"+data},"latest"])
    return "REVERT "+dec(r["error"]) if "error" in r else "RETURN "+r["result"][:70]
def pause_state(s):
    key=bytes.fromhex(s).ljust(32,b"\x00")+(1000005).to_bytes(32,"big")
    return int(rpc("eth_getStorageAt",[ROUTER,"0x"+k(key).hex(),"latest"])["result"],16)
def batch(items):
    n=len(items); offs=[]; tail=""; cur=32*n
    for it in items:
        offs.append(cur); ln=len(it)//2
        el=W(ln)+it.ljust(((ln+31)//32)*64,"0")
        tail+=el; cur+=len(el)//2
    return W(0x20)+W(n)+"".join(W(o) for o in offs)+tail
print("# A. pause flag of selectors missing from the S13 census")
for nm in ["pause(bytes4[])","unpause(bytes4[])","addPauseGuardians(address[])","removePauseGuardians(address[])",
           "batchExecutor(bytes[])","appointToOwnership(address)","confirmAppointmentToOwnership()","initialize(bool)",
           "pauseWelcomeMail(address,uint256)"]:
    print(f"  {sel(nm)} paused={pause_state(sel(nm))}  {nm}")
print("\n# B. bare selector, no args: does the pause check precede ABI decoding?")
tests=[("openSwapPayFixed28daysStEth"+ST,"paused?"),("openSwapPayFixed60daysStEth"+ST,"paused?"),
       ("openSwapPayFixed90daysStEth"+ST,"paused?"),("openSwapReceiveFixed60daysStEth"+ST,"paused?"),
       ("openSwapPayFixed60daysUsdc"+LEG,"paused?"),("closeSwapsStEth(address,uint256[],uint256[],(%s,%s))"%(RI,RI),"not paused"),
       ("provideLiquidityStEth(address,uint256)","not paused")]
for sig,tag in tests:
    print(f"  {tag:11s} {sel(sig)} {sig.split('(')[0]:34s} {call(sel(sig))}")
print("\n# C. nesting through batchExecutor (EOA caller)")
paused_open="%s%s"%(sel("openSwapPayFixed60daysStEth"+ST), W(0)*1)
nested=[
 ("empty", []),
 ("[pause(bytes4[])]", ["f8ddf397"+W(0x20)+W(0)]),
 ("[transferToTreasury(stETH,0)]", [sel("transferToTreasury(address,uint256)")+W(int(STETH,16))+W(0)]),
 ("[provideLiquidityStEth(deadbeef,0)]", [sel("provideLiquidityStEth(address,uint256)")+W(int(EOA,16))+W(0)]),
 ("[openSwapPayFixed60daysStEth(bare)]", [sel("openSwapPayFixed60daysStEth"+ST)]),
 ("[openSwapPayFixed28daysUsdc(bare)]", [sel("openSwapPayFixed28daysUsdc"+LEG)]),
]
for tag,items in nested:
    print(f"  batchExecutor {tag:38s} {call(sel('batchExecutor(bytes[])')+batch(items))}")
