"""Generate BirdBuddy's nature-inspired bird portraits and garden hero art.

Produces self-contained SVG artwork in ``static/img/birds/`` — no external
fonts, network requests, or image credentials required. Each portrait uses a
soft bokeh backdrop, earthy perch, and species-accurate plumage so the
mobile-first UI feels photographic and cohesive.

Run from the project root:

    python scripts/generate_bird_art.py
"""

from __future__ import annotations

from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1] / "static" / "img" / "birds"

# Species-specific palettes and silhouette traits.
SPECIES = {
    "american-robin": dict(
        bg1="#F3EAD7", bg2="#C6D8C4", accent="#C86443",
        body="#4B5557", breast="#C86443", belly="#E8D7BE", wing="#384346",
        head="#414C4E", tail="#333D40", beak="#D9A23C",
        tail_len=150, body_rx=112, body_ry=84, head_r=56,
    ),
    "northern-cardinal": dict(
        bg1="#F4E8D6", bg2="#C9D6C6", accent="#C93F46",
        body="#C93F46", breast="#D64A4F", belly="#B83840", wing="#A93039",
        head="#D14046", tail="#A8323A", beak="#E08D3C",
        crest=True, tail_len=165, body_rx=108, body_ry=82, head_r=56,
    ),
    "blue-jay": dict(
        bg1="#EFEAD9", bg2="#BFD4D6", accent="#3D74B2",
        body="#3B74B8", breast="#EEF1EB", belly="#E4E9E2", wing="#2E5D99",
        head="#3C75B8", tail="#2C5A94", beak="#3D4748",
        necklace=True, wing_bars=True, tail_len=175, body_rx=110, body_ry=82, head_r=56,
    ),
    "black-capped-chickadee": dict(
        bg1="#F5EEDF", bg2="#CDDCC8", accent="#333C42",
        body="#5D6663", breast="#F3EEE0", belly="#E9E3D2", wing="#454F4D",
        head="#2B3338", tail="#3B4442", beak="#3A3E3D",
        cheek=True, bib=True, tail_len=135, body_rx=94, body_ry=76, head_r=54,
    ),
    "house-sparrow": dict(
        bg1="#F2E7D5", bg2="#D3D2BE", accent="#8A6348",
        body="#8C745C", breast="#E8DFCC", belly="#E0D6C2", wing="#6B523D",
        head="#7C7D7B", tail="#6A5645", beak="#3D3832",
        nape_chestnut=True, bib=True, wing_bars=True, tail_len=125, body_rx=100, body_ry=78, head_r=52,
    ),
    "mourning-dove": dict(
        bg1="#F5ECDC", bg2="#D4D8C8", accent="#A88D7B",
        body="#A69082", breast="#BCA394", belly="#D6C4B4", wing="#8E796D",
        head="#B59C8E", tail="#7D6A60", beak="#574B44",
        tail_len=210, body_rx=104, body_ry=76, head_r=48, eye_ring=True,
    ),
    "american-goldfinch": dict(
        bg1="#F7EFD6", bg2="#D4DEC0", accent="#E5B935",
        body="#EAC33F", breast="#F1D253", belly="#F3DD7A", wing="#2F3436",
        head="#ECC545", tail="#2F3436", beak="#D9A24B",
        wing_bars=True, tail_len=115, body_rx=92, body_ry=74, head_r=52,
    ),
    "downy-woodpecker": dict(
        bg1="#EFE6D5", bg2="#BFD1BF", accent="#2E363A",
        body="#F3EFE4", breast="#F5F1E6", belly="#EDE7D8", wing="#2D3438",
        head="#F3EFE4", tail="#2C3337", beak="#3A3D3D",
        red_nape=True, wing_bars=True, tail_len=130, body_rx=98, body_ry=80, head_r=52,
    ),
    "european-starling": dict(
        bg1="#EEE9DC", bg2="#BFCBC6", accent="#3F4B59",
        body="#39434F", breast="#414C58", belly="#3B4550", wing="#2F3A47",
        head="#3A4854", tail="#2D3743", beak="#D5A443",
        iridescent=True, tail_len=135, body_rx=106, body_ry=80, head_r=52,
    ),
    "carolina-wren": dict(
        bg1="#F3E9D6", bg2="#C7D4BE", accent="#A46E46",
        body="#A66F47", breast="#D6B38C", belly="#CFA780", wing="#8C5C3C",
        head="#A76F48", tail="#8F5E3E", beak="#6B5744",
        eyebrow=True, tail_len=150, body_rx=96, body_ry=78, head_r=52,
    ),
    "ruby-throated-hummingbird": dict(
        bg1="#F6ECD9", bg2="#C8DCC6", accent="#B94450",
        body="#3C8C6F", breast="#E5EADD", belly="#DDE6D8", wing="#6F9C8D",
        head="#3C8C6F", tail="#2C6E58", beak="#2C3432",
        ruby_throat=True, hovering=True, tail_len=120, body_rx=78, body_ry=62, head_r=44,
    ),
    "american-crow": dict(
        bg1="#EDE7DA", bg2="#BAC9C0", accent="#272D31",
        body="#262C30", breast="#2D3438", belly="#282E32", wing="#1E2428",
        head="#242A2E", tail="#1E2428", beak="#1E2325",
        tail_len=175, body_rx=116, body_ry=86, head_r=56,
    ),
}


def defs(uid: str, p: dict) -> str:
    return f"""
  <defs>
    <linearGradient id="bg-{uid}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{p['bg1']}"/>
      <stop offset="100%" stop-color="{p['bg2']}"/>
    </linearGradient>
    <radialGradient id="glow-{uid}" cx="0.72" cy="0.22" r="0.6">
      <stop offset="0%" stop-color="#FFF8E6" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#FFF8E6" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="body-{uid}" x1="0.2" y1="0" x2="0.8" y2="1">
      <stop offset="0%" stop-color="{p['body']}"/>
      <stop offset="100%" stop-color="{p['wing']}"/>
    </linearGradient>
    <linearGradient id="breast-{uid}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{p['breast']}"/>
      <stop offset="100%" stop-color="{p['belly']}"/>
    </linearGradient>
    <filter id="bokeh-{uid}" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="18"/>
    </filter>
    <filter id="soft-{uid}" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3"/>
    </filter>
    <filter id="shadow-{uid}" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="10" stdDeviation="12" flood-color="#1F3A2C" flood-opacity="0.22"/>
    </filter>
  </defs>"""


def backdrop(uid: str) -> str:
    return f"""
  <rect width="800" height="600" fill="url(#bg-{uid})"/>
  <rect width="800" height="600" fill="url(#glow-{uid})"/>
  <g filter="url(#bokeh-{uid})" opacity="0.55">
    <circle cx="120" cy="120" r="72" fill="#FFF7E2"/>
    <circle cx="690" cy="140" r="95" fill="#F7E2B8"/>
    <circle cx="615" cy="480" r="80" fill="#9FBF9E"/>
    <circle cx="160" cy="470" r="65" fill="#E7C89A"/>
    <circle cx="430" cy="90" r="48" fill="#FFFFFF"/>
  </g>
  <path d="M0 470 Q160 420 320 460 T640 440 T800 470 L800 600 L0 600Z" fill="#799579" opacity="0.20"/>
  <path d="M0 520 Q200 470 420 510 T800 490 L800 600 L0 600Z" fill="#4F7258" opacity="0.16"/>"""


def bird_portrait(slug: str, p: dict) -> str:
    uid = slug.replace("-", "")
    cx, cy = 405, 325
    rx, ry = p["body_rx"], p["body_ry"]
    hr = p["head_r"]
    hx, hy = cx + rx * 0.62, cy - ry * 0.72
    tail = p["tail_len"]
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" role="img" aria-label="{slug.replace("-", " ").title()} bird portrait">',
              defs(uid, p), backdrop(uid)]

    # Perch or flower setting.
    if p.get("hovering"):
        pieces.append(f"""
  <g opacity="0.9">
    <path d="M655 600 C640 500 665 420 650 330" stroke="#4C7A56" stroke-width="12" fill="none" stroke-linecap="round"/>
    <path d="M652 420 C600 395 590 350 620 320 C655 335 665 380 652 420Z" fill="#C34A50"/>
    <path d="M652 420 C700 395 715 350 685 320 C650 335 640 380 652 420Z" fill="#D86062"/>
    <circle cx="652" cy="318" r="16" fill="#E9B44E"/>
    <path d="M652 470 C590 450 575 405 610 385 C645 400 660 440 652 470Z" fill="#B8444B" opacity="0.9"/>
  </g>""")
    else:
        pieces.append(f"""
  <path d="M40 500 C220 455 520 470 780 430" stroke="{p.get('perch', '#6B523D')}" stroke-width="20"
        stroke-linecap="round" fill="none" opacity="0.85"/>
  <path d="M150 474 C140 440 160 425 185 432" stroke="#6E8F68" stroke-width="8" stroke-linecap="round" fill="none"/>
  <path d="M185 432 C165 412 140 418 135 438 C152 448 172 446 185 432Z" fill="#7A9D72"/>
  <path d="M620 452 C640 420 670 415 690 430" stroke="#6E8F68" stroke-width="7" stroke-linecap="round" fill="none"/>
  <path d="M690 430 C675 405 645 405 636 425 C654 440 676 442 690 430Z" fill="#89AA7E"/>""")

    pieces.append(f'<g filter="url(#shadow-{uid})">')

    # Tail feathers (extending down-left).
    pieces.append(f"""
    <path d="M{cx - rx*0.55:.0f} {cy + ry*0.25:.0f}
             L{cx - rx*0.85 - tail*0.55:.0f} {cy + ry*0.45 + tail*0.62:.0f}
             L{cx - rx*0.55 - tail*0.35:.0f} {cy + ry*0.62 + tail*0.58:.0f}
             L{cx - rx*0.1:.0f} {cy + ry*0.72:.0f}Z"
          fill="{p['tail']}"/>
    <path d="M{cx - rx*0.35:.0f} {cy + ry*0.45:.0f}
             L{cx - rx*0.45 - tail*0.55:.0f} {cy + ry*0.55 + tail*0.66:.0f}
             L{cx - rx*0.15 - tail*0.35:.0f} {cy + ry*0.7 + tail*0.55:.0f}
             L{cx + rx*0.15:.0f} {cy + ry*0.68:.0f}Z"
          fill="{p['wing']}" opacity="0.85"/>""")

    # Body & breast.
    pieces.append(f"""
    <ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" transform="rotate(-14 {cx} {cy})"
             fill="url(#body-{uid})"/>
    <path d="M{cx - rx*0.2:.0f} {cy - ry*0.75:.0f}
             C{cx + rx*0.7:.0f} {cy - ry*0.85:.0f}, {cx + rx*1.05:.0f} {cy + ry*0.1:.0f}, {cx + rx*0.55:.0f} {cy + ry*0.85:.0f}
             C{cx + rx*0.05:.0f} {cy + ry*1.05:.0f}, {cx - rx*0.55:.0f} {cy + ry*0.55:.0f}, {cx - rx*0.2:.0f} {cy - ry*0.75:.0f}Z"
             fill="url(#breast-{uid})"/>""")

    # Folded wing with feather detail.
    pieces.append(f"""
    <path d="M{cx - rx*0.45:.0f} {cy - ry*0.35:.0f}
             C{cx - rx*0.9:.0f} {cy + ry*0.15:.0f}, {cx - rx*0.35:.0f} {cy + ry*0.95:.0f}, {cx + rx*0.28:.0f} {cy + ry*0.62:.0f}
             C{cx + rx*0.05:.0f} {cy + ry*0.2:.0f}, {cx - rx*0.05:.0f} {cy - ry*0.15:.0f}, {cx - rx*0.45:.0f} {cy - ry*0.35:.0f}Z"
          fill="{p['wing']}"/>
    <path d="M{cx - rx*0.55:.0f} {cy + ry*0.1:.0f} Q{cx - rx*0.1:.0f} {cy + ry*0.5:.0f} {cx + rx*0.18:.0f} {cy + ry*0.55:.0f}"
          fill="none" stroke="#FFFFFF" stroke-opacity="0.28" stroke-width="5" stroke-linecap="round"/>""")

    if p.get("wing_bars"):
        for i in range(3):
            y = cy + ry * (0.05 + i * 0.17)
            pieces.append(
                f'<path d="M{cx - rx*0.52:.0f} {y:.0f} Q{cx - rx*0.15:.0f} {y + 16:.0f} {cx + rx*0.12:.0f} {y + 24:.0f}" '
                f'fill="none" stroke="#F6F1E4" stroke-opacity="0.75" stroke-width="7" stroke-linecap="round"/>'
            )

    # Head & markings.
    pieces.append(f'<circle cx="{hx:.0f}" cy="{hy:.0f}" r="{hr}" fill="{p["head"]}"/>')

    if p.get("crest"):
        pieces.append(f"""
    <path d="M{hx - hr*0.45:.0f} {hy - hr*0.7:.0f}
             Q{hx - hr*0.15:.0f} {hy - hr*1.85:.0f}, {hx + hr*0.35:.0f} {hy - hr*0.9:.0f}
             Q{hx + hr*0.05:.0f} {hy - hr*0.95:.0f}, {hx - hr*0.45:.0f} {hy - hr*0.7:.0f}Z"
          fill="{p['head']}"/>""")
    if p.get("cheek"):
        pieces.append(f'<ellipse cx="{hx + hr*0.05:.0f}" cy="{hy + hr*0.08:.0f}" rx="{hr*0.55:.0f}" ry="{hr*0.42:.0f}" fill="#F5F1E6"/>')
    if p.get("bib"):
        pieces.append(f'<path d="M{hx + hr*0.2:.0f} {hy + hr*0.5:.0f} Q{hx + hr*0.55:.0f} {hy + hr*1.15:.0f} {hx + hr*0.05:.0f} {hy + hr*1.25:.0f} Q{hx - hr*0.25:.0f} {hy + hr*0.85:.0f} {hx + hr*0.2:.0f} {hy + hr*0.5:.0f}Z" fill="{"#2B3133" if slug == "black-capped-chickadee" else "#3A3732"}"/>')
    if p.get("necklace"):
        pieces.append(f'<path d="M{hx - hr*0.2:.0f} {hy + hr*0.65:.0f} Q{hx + hr*0.35:.0f} {hy + hr*1.15:.0f} {hx + hr*0.95:.0f} {hy + hr*0.55:.0f}" fill="none" stroke="#1E272B" stroke-width="11" stroke-linecap="round"/>')
    if p.get("eyebrow"):
        pieces.append(f'<path d="M{hx - hr*0.5:.0f} {hy - hr*0.2:.0f} Q{hx + hr*0.15:.0f} {hy - hr*0.55:.0f} {hx + hr*0.75:.0f} {hy - hr*0.15:.0f}" fill="none" stroke="#F7EFE0" stroke-width="10" stroke-linecap="round"/>')
    if p.get("nape_chestnut"):
        pieces.append(f'<path d="M{hx - hr*0.75:.0f} {hy - hr*0.25:.0f} Q{hx - hr*0.2:.0f} {hy - hr*0.5:.0f} {hx - hr*0.15:.0f} {hy + hr*0.2:.0f} Q{hx - hr*0.6:.0f} {hy + hr*0.25:.0f} {hx - hr*0.75:.0f} {hy - hr*0.25:.0f}Z" fill="#A65639"/>')
    if p.get("red_nape"):
        pieces.append(f'<ellipse cx="{hx - hr*0.55:.0f}" cy="{hy - hr*0.2:.0f}" rx="14" ry="20" fill="#C4403C"/>')
    if p.get("ruby_throat"):
        pieces.append(f'<path d="M{hx + hr*0.15:.0f} {hy + hr*0.42:.0f} Q{hx + hr*0.8:.0f} {hy + hr*0.45:.0f} {hx + hr*0.55:.0f} {hy + hr*1.15:.0f} Q{hx + hr*0.05:.0f} {hy + hr*0.95:.0f} {hx + hr*0.15:.0f} {hy + hr*0.42:.0f}Z" fill="#C23A4B"/>')
    if p.get("iridescent"):
        pieces.append(f'<ellipse cx="{cx - rx*0.15:.0f}" cy="{cy - ry*0.1:.0f}" rx="{rx*0.42:.0f}" ry="{ry*0.3:.0f}" fill="#6B8A7D" opacity="0.28" filter="url(#soft-{uid})"/>')

    # Eye & beak.
    eye_x, eye_y = hx + hr * 0.42, hy - hr * 0.12
    if p.get("eye_ring"):
        pieces.append(f'<circle cx="{eye_x:.0f}" cy="{eye_y:.0f}" r="11" fill="#E8B968"/>')
    pieces.append(f'<circle cx="{eye_x:.0f}" cy="{eye_y:.0f}" r="7.5" fill="#1D2422"/>')
    pieces.append(f'<circle cx="{eye_x + 2.5:.0f}" cy="{eye_y - 2.5:.0f}" r="2.4" fill="#FFFFFF"/>')

    beak_len = 120 if p.get("hovering") else 34
    beak_tip_x = hx + hr * 0.82 + beak_len
    beak_tip_y = hy + hr * 0.05 - (18 if p.get("hovering") else 0)
    pieces.append(f"""
    <path d="M{hx + hr*0.75:.0f} {hy - hr*0.02:.0f}
             L{beak_tip_x:.0f} {beak_tip_y:.0f}
             L{hx + hr*0.75:.0f} {hy + hr*0.26:.0f}Z"
          fill="{p['beak']}"/>""")

    if p.get("hovering"):
        # Motion-softened wings for the hummingbird.
        pieces.append(f"""
    <ellipse cx="{cx - 22}" cy="{cy - 95}" rx="96" ry="26" transform="rotate(-28 {cx - 22} {cy - 95})"
             fill="#CBDCD3" opacity="0.55" filter="url(#soft-{uid})"/>
    <ellipse cx="{cx - 22}" cy="{cy + 15}" rx="86" ry="22" transform="rotate(22 {cx - 22} {cy + 15})"
             fill="#B9CEC4" opacity="0.45" filter="url(#soft-{uid})"/>""")

    # Legs for perched birds.
    if not p.get("hovering"):
        leg_x = cx + rx * 0.12
        leg_y = cy + ry * 0.8
        pieces.append(f"""
    <path d="M{leg_x:.0f} {leg_y:.0f} L{leg_x - 4:.0f} 470 M{leg_x + 18:.0f} {leg_y - 4:.0f} L{leg_x + 16:.0f} 468"
          stroke="{p['beak']}" stroke-width="6" stroke-linecap="round" fill="none"/>""")

    pieces.append("</g>")
    pieces.append(f"""
  <rect width="800" height="600" fill="none" stroke="#FFFFFF" stroke-opacity="0.25" stroke-width="2"/>
</svg>""")
    return "\n".join(pieces)


def hero_art() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" role="img" aria-label="Sunlit backyard garden with birds">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0.4" y2="1">
      <stop offset="0%" stop-color="#F8EED6"/>
      <stop offset="55%" stop-color="#D9E4CE"/>
      <stop offset="100%" stop-color="#8FAE91"/>
    </linearGradient>
    <radialGradient id="sun" cx="0.78" cy="0.22" r="0.45">
      <stop offset="0%" stop-color="#FFF6D8" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#FFF6D8" stop-opacity="0"/>
    </radialGradient>
    <filter id="hb" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="24"/></filter>
  </defs>
  <rect width="1200" height="675" fill="url(#sky)"/>
  <rect width="1200" height="675" fill="url(#sun)"/>
  <g filter="url(#hb)" opacity="0.55">
    <circle cx="140" cy="130" r="95" fill="#FFF8E8"/>
    <circle cx="1040" cy="180" r="120" fill="#F6DFB4"/>
    <circle cx="880" cy="520" r="110" fill="#7CA27F"/>
    <circle cx="320" cy="540" r="90" fill="#E6C796"/>
  </g>
  <path d="M0 460 Q250 395 520 445 T1200 410 L1200 675 L0 675Z" fill="#6C926F" opacity="0.45"/>
  <path d="M0 540 Q300 480 620 525 T1200 490 L1200 675 L0 675Z" fill="#3F6B4E" opacity="0.55"/>
  <path d="M0 610 Q300 570 620 600 T1200 575 L1200 675 L0 675Z" fill="#244C37" opacity="0.7"/>
  <path d="M120 600 C220 510 440 515 560 470" stroke="#6B523D" stroke-width="18" stroke-linecap="round" fill="none"/>
  <!-- Rustic feeder -->
  <g transform="translate(760 420)">
    <rect x="0" y="0" width="120" height="70" rx="14" fill="#8A6847"/>
    <path d="M-12 0 L60 -42 L132 0Z" fill="#6B523D"/>
    <rect x="28" y="18" width="64" height="26" rx="8" fill="#E5C58C"/>
    <path d="M60 70 L60 180" stroke="#6B523D" stroke-width="10" stroke-linecap="round"/>
  </g>
  <!-- Cardinal silhouette -->
  <g transform="translate(360 415)">
    <path d="M-70 20 L-135 70 L-88 65 L-40 45Z" fill="#A93039"/>
    <ellipse cx="0" cy="0" rx="72" ry="52" transform="rotate(-12)" fill="#C93F46"/>
    <circle cx="52" cy="-42" r="34" fill="#D14046"/>
    <path d="M32 -68 Q46 -110 70 -72Z" fill="#D14046"/>
    <path d="M84 -44 L112 -38 L84 -28Z" fill="#E08D3C"/>
    <circle cx="64" cy="-48" r="5" fill="#1D2422"/>
  </g>
  <!-- Chickadee silhouette -->
  <g transform="translate(880 350) scale(0.72)">
    <path d="M-58 16 L-115 58 L-75 55 L-32 38Z" fill="#3B4442"/>
    <ellipse cx="0" cy="0" rx="62" ry="46" transform="rotate(-12)" fill="#5D6663"/>
    <ellipse cx="14" cy="14" rx="36" ry="28" fill="#F3EEE0"/>
    <circle cx="42" cy="-34" r="34" fill="#2B3338"/>
    <ellipse cx="48" cy="-28" rx="18" ry="14" fill="#F5F1E6"/>
    <path d="M74 -34 L96 -30 L74 -22Z" fill="#3A3E3D"/>
    <circle cx="56" cy="-40" r="5" fill="#1D2422"/>
  </g>
  <!-- Wildflowers -->
  <g fill="#E9C77B">
    <circle cx="140" cy="585" r="10"/><circle cx="175" cy="565" r="8"/>
    <circle cx="1050" cy="590" r="11"/><circle cx="1090" cy="570" r="9"/>
  </g>
</svg>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for slug, params in SPECIES.items():
        path = OUT_DIR / f"{slug}.svg"
        path.write_text(bird_portrait(slug, params), encoding="utf-8")
        print(f"Wrote {path.relative_to(OUT_DIR.parents[2])}")
    hero = OUT_DIR / "hero-garden.svg"
    hero.write_text(hero_art(), encoding="utf-8")
    print(f"Wrote {hero.relative_to(OUT_DIR.parents[2])}")


if __name__ == "__main__":
    main()
