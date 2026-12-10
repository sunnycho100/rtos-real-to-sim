# shim: the lpips package API over torchmetrics' LPIPS (the sealed scorer's backend); inputs already in [-1, 1]
from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity as _L
class LPIPS:
    def __init__(self, net="alex", verbose=False):
        self.m = _L(net_type=net, normalize=False)
    def __call__(self, a, b):
        return self.m(a.clamp(-1, 1), b.clamp(-1, 1))
