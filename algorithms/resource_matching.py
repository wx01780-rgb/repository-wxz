"""M2. Explicit demand-resource interactions, no target or future data."""
import torch
from torch import nn


class NeedFusion(nn.Module):
    width = 4

    def forward(self,x,y,pair):
        # x columns 19:22 = time to deadline / 5, priority / 2, slack / 5.
        elapsed = pair[:,1]+pair[:,2]+pair[:,3]
        urgency = x[:,20]*torch.sigmoid(-x[:,21])
        return torch.stack([x[:,20]*torch.relu(elapsed-x[:,19]),
                            urgency*pair[:,8],urgency*y[:,8],
                            x[:,20]*pair[:,2]],-1)
