"""Packs the baked light into small web images.   python tools/light_map.py work/court studio/assets/court"""
import sys, os, numpy as np, cv2
w, A = sys.argv[1:3]; os.makedirs(A, exist_ok=True); a = np.load(w + '/bake.npy').astype(np.float32); MAX = 4.0
v = (np.clip(a / MAX, 0, 1) ** (1 / 2.4) * 255); v = cv2.bilateralFilter(v, 7, 12, 3.); v = np.clip(v + np.random.default_rng(1).uniform(-.5, .5, v.shape[:2])[..., None], 0, 255).round().astype(np.uint8)[..., ::-1]
for n, s in (('light', len(v)), ('light_small', 1536)): cv2.imwrite(f'{A}/{n}.webp', v if s == len(v) else cv2.resize(v, (s, s), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_WEBP_QUALITY, 90]); print(n, s, os.path.getsize(f'{A}/{n}.webp') // 1000, 'KB')
