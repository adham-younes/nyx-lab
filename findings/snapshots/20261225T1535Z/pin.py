import json, urllib.request
RPC="https://ethereum-rpc.publicnode.com"
T=[("ipUSDC","0x7c0e72f431FD69560D951e4C04A4de3657621a88",6,92585.338040),
   ("ipUSDT","0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",6,17052.702394),
   ("ipweETH","0xaC5B04988BC71bEE96f8D93040777Db3ef166125",18,0.486320372188819783),
   ("ipstETH","0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",18,30.334747878354629775)]
def rpc(m,p):
    r=urllib.request.Request(RPC,data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(r,timeout=25))["result"]
blk=int(rpc("eth_blockNumber",[]),16); print("block",blk)
for name,addr,dec,prev in T:
    out=rpc("eth_call",[{"to":addr,"data":"0x18160ddd"},"latest"])
    v=int(out,16)/10**dec
    print(f"{name:8s} supply={v:.18f}  prev(S28)={prev:.18f}  delta={v-prev:+.18f}")
