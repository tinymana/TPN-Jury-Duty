"""Picks the pictures for the evidence tags out of Material Design Icons (Apache 2.0).   python tools/icons.py node_modules/@mdi/svg/svg"""
import json, os, re, sys
D = sys.argv[1]; W = dict(pizza="pizza", seat="seat-recline-normal", thermo="thermometer", cart="cart", check="receipt-text", phone="phone-in-talk", book="book-open-variant", blower="weather-windy", party="party-popper", mail="email", burrito="taco", mushroom="mushroom", dog="dog-side", fence="fence", towel="paper-roll", cereal="package-variant", checkers="checkerboard", candle="candle", jet="airplane", ball="baseball", house="ghost", tomato="food-apple", fire="fire", cat="cat", figure="human-handsup", chicken="food-drumstick", cake="cake-variant", fish="fish", plank="ruler", armor="shield", crown="crown", pistol="pistol", foot="foot-print", guinea="rodent", bingo="grid", pub="glass-mug-variant", scale="scale-balance", gavel="gavel", ear="ear-hearing", chairs="account-group", pen="pen", door="door", doc="file-document")
out = {}
for k, n in W.items():
    p = os.path.join(D, n + ".svg")
    if not os.path.exists(p): print("missing", k, n); continue
    out[k] = re.search(r' d="([^"]+)"', open(p).read())[1]
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "studio", "src", "icons.js"), "w").write("// Material Design Icons, Apache 2.0. Made by tools/icons.py\nexport const ICONS = " + json.dumps(out) + "\n"); print(len(out))
