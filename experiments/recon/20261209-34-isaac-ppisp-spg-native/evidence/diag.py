import numpy as np, json
from PIL import Image
R=__import__('os').path.expanduser('~/recon/run/')
L=lambda p: np.asarray(Image.open(R+p).convert('RGB'),dtype=np.float64)
ps=lambda a,b: 10*np.log10(255**2/np.mean((a-b)**2))
out={}
for i in range(6):
    a=L(f'c34/isaac/authored_{i}.png'); on=L(f'r5_ppisp_off/cap3m_ppisp/on/render_{i}.png')
    off=L(f'r5_ppisp_off/cap3m_ppisp/off/render_{i}.png'); real=L(f'r5_ppisp_off/cap3m_ppisp/on/real_{i}.png')
    pl=L(f'c34/isaac/plain_{i}.png')
    # best per-channel power fit a' = 255*(a/255)^g matching on
    best=max(((ps(255*(a/255)**g,on),g) for g in np.arange(0.5,4.01,0.05)))
    out[i]=dict(mean_authored=round(a.mean(),2),mean_on=round(on.mean(),2),mean_off=round(off.mean(),2),mean_real=round(real.mean(),2),
      mean_plain=round(pl.mean(),2),psnr_vs_on=round(ps(a,on),2),psnr_vs_off=round(ps(a,off),2),psnr_vs_real=round(ps(a,real),2),
      sat_frac=round(float((a.max(2)>=254).mean()),3),best_power=round(best[1],2),psnr_on_after_power=round(best[0],2))
p=L('c34/isaac/posctl_0.png'); a=L('c34/isaac/authored_0.png'); d=np.abs(p-a)
out['posctl']=dict(mean=round(d.mean(),3),p99=float(np.percentile(d,99)),frac_gt2=round(float((d>2).mean()),4))
print(json.dumps(out,indent=1))
