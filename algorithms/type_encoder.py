"""M1 candidates. The label-only concatenation control is B1."""
import torch
from torch import nn


class TypeEncoder(nn.Module):
    def __init__(self,h,method):
        super().__init__()
        self.mode = method
        self.project = nn.Linear(5,2*h if method=='B2' else h,bias=False)
        self.scale = h**-.5

    def forward(self,t,types,graph):
        projected = self.project(types)
        if self.mode=='B2':
            gain,offset = projected.chunk(2,-1)
            return t*(1+torch.tanh(gain))+offset
        # A type query scores each different neighbour key. A row constant
        # alone would disappear under softmax.
        score = (projected@t.transpose(-1,-2))*self.scale
        weights = score.masked_fill(~graph,-1e9).softmax(-1)
        return t + weights@t
