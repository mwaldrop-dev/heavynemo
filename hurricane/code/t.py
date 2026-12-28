import torch,time,torch.nn as nn
torch.set_num_threads(4); print(torch.__version__)
class B(nn.Module):
    def __init__(s,d=1024,h=16):
        super().__init__(); s.n1=nn.LayerNorm(d);s.q=nn.Linear(d,3*d);s.p=nn.Linear(d,d);s.n2=nn.LayerNorm(d);s.m=nn.Sequential(nn.Linear(d,4*d),nn.GELU(),nn.Linear(4*d,d));s.h=h
    def forward(s,x):
        b,n,d=x.shape;q,k,v=s.q(s.n1(x)).view(b,n,3,s.h,d//s.h).permute(2,0,3,1,4)
        x=x+s.p(nn.functional.scaled_dot_product_attention(q,k,v).transpose(1,2).reshape(b,n,d));return x+s.m(s.n2(x))
m=nn.Sequential(*[B() for _ in range(24)]).eval()
with torch.inference_mode():
    for n,l in((256,'256px chip, 16px patches'),(1024,'256px chip, 8px patches (Clay-sized) = 512px chip at 16px')):
        x=torch.randn(4,n,1024); m(x); t=time.time(); 
        for _ in range(3): m(x)
        print(l,round(12/(time.time()-t),2),'chips/s on 4 cores')
