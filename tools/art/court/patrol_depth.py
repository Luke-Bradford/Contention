"""Estimate relative surface positions on the two original Patrol sheets."""
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image
import torch
from transformers import AutoModelForDepthEstimation, AutoImageProcessor

ROOT = Path(__file__).resolve().parents[3]/'Saved/Court/Field/Patrol'


@torch.inference_mode()
def main():
    where = ROOT/'depth'
    expected = '3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70'
    if hashlib.sha256((where/'model.safetensors').read_bytes()).hexdigest() != expected:
        raise ValueError('Check the pinned V2 small weights')
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = AutoModelForDepthEstimation.from_pretrained(where, local_files_only=True).eval().to(device)
    processor = AutoImageProcessor.from_pretrained(where, local_files_only=True, use_fast=False)
    for team in ('adc', 'edp'):
        sheet = Image.open(ROOT/f'{team}.png').convert('RGB')
        depths = []
        for x in (40, 508, 984):
            view = sheet.crop((x, 0, x+504, 1024))
            samples = []
            for resolution in (392, 518, 644):
                batch = processor(images=view, size=dict(width=resolution, height=resolution),
                                  return_tensors='pt').pixel_values.to(device)
                d = model(pixel_values=torch.cat((batch, batch.flip(3)))).predicted_depth
                d = torch.nn.functional.interpolate(d[:, None], size=(1024, 504),
                                                     mode='bicubic', align_corners=False)[:, 0]
                for field in (d[0], d[1].flip(1)):
                    z = field.cpu().numpy()
                    samples.append(z / np.percentile(z, 95))
            depths.append(np.mean(samples, axis=0))
        np.save(ROOT/f'{team}-depth.npy', np.float32(depths))
        print(team, 'relative depth range', np.min(depths), np.max(depths), flush=True)


if __name__ == '__main__':
    main()
