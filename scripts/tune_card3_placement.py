import os
import sys
from PIL import Image

sys.path.append("c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/scripts")
import generate_efootball_pubg_cards as gen

# Let's customize Card 3 positioning:
# Scale target_h to 0.77 * HEIGHT (approx 785 px), char_y = int(HEIGHT * 0.065)
base_brain = "C:/Users/Smart Pc/.gemini/antigravity/brain/58dcc602-5f91-4836-952d-3dd9186027d8"
cutouts_dir = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/cutouts"
dest_frontend = "c:/Users/Smart Pc/Downloads/Loyihalar/Fx TDM matchbot/frontend/public/images/cards"

# Update generate_efootball_pubg_cards.py logic for card 3:
c3 = {
    'id': 3,
    'name': 'CRIMSON SHINOBI',
    'rating': 97,
    'sub': 'STEALTH ASSASSIN // SILENT KILL',
    'code': 'FX-03',
    'cutout': os.path.join(cutouts_dir, 'cutout_03.png')
}

# In composite_card, let's see how card 3 is scaled and positioned
def composite_card_tuned(card_data, cutout_path, output_png_path, target_h_ratio=0.76, y_ratio=0.065):
    card_idx = card_data['id']
    name = card_data['name']
    rating = card_data['rating']
    sub = card_data.get('sub', 'TACTICAL OPERATIVE')
    code = card_data.get('code', f"FX-{str(card_idx).zfill(2)}")
    
    card_bg = gen.create_pubg_efootball_background(card_idx)
    char_cutout = Image.open(cutout_path).convert("RGBA")
    cw, ch = char_cutout.size
    
    target_h = int(gen.HEIGHT * target_h_ratio)
    scale = target_h / float(ch)
    new_w = int(cw * scale)
    new_h = int(ch * scale)
    
    char_resized = char_cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)
    enh_contrast = gen.ImageEnhance.Contrast(char_resized)
    char_resized = enh_contrast.enhance(1.15)
    enh_sharpness = gen.ImageEnhance.Sharpness(char_resized)
    char_resized = enh_sharpness.enhance(1.22)
    
    char_x = (gen.WIDTH - new_w) // 2
    char_y = int(gen.HEIGHT * y_ratio)
    
    rim_glow = gen.apply_neon_rim_glow(char_resized, glow_color=(74, 222, 128))
    card_bg.alpha_composite(rim_glow, (char_x, char_y))
    card_bg.alpha_composite(char_resized, (char_x, char_y))
    
    # Foreground HUD
    hud_img = Image.new("RGBA", (gen.WIDTH, gen.HEIGHT), (0, 0, 0, 0))
    hud_draw = gen.ImageDraw.Draw(hud_img)
    
    font_rating = gen.get_font(gen.FONT_IMPACT, 82, gen.FONT_AGENCY_BOLD)
    font_stage = gen.get_font(gen.FONT_AGENCY_BOLD, 36, gen.FONT_IMPACT)
    font_name = gen.get_font(gen.FONT_AGENCY_BOLD, 52, gen.FONT_IMPACT)
    font_name_sub = gen.get_font(gen.FONT_AGENCY_BOLD, 22, gen.FONT_IMPACT)
    font_badge = gen.get_font(gen.FONT_AGENCY_BOLD, 20, gen.FONT_IMPACT)
    font_fx_logo = gen.get_font(gen.FONT_AGENCY_BOLD, 38, gen.FONT_IMPACT)
    
    # Top-Left Telemetry
    hud_draw.text((44, 38), str(rating), font=font_rating, fill=(0, 0, 0, 220))
    hud_draw.text((42, 36), str(rating), font=font_rating, fill=(255, 255, 255, 255))
    hud_draw.text((44, 128), "STAGE", font=font_name_sub, fill=(134, 239, 172, 220))
    hud_draw.text((106, 122), "I", font=font_stage, fill=(250, 204, 21, 255))
    
    # Crest Badge
    badge_x, badge_y = 42, 168
    badge_w, badge_h = 100, 52
    hud_draw.polygon([
        (badge_x, badge_y + 8), (badge_x + 8, badge_y),
        (badge_x + badge_w - 8, badge_y), (badge_x + badge_w, badge_y + 8),
        (badge_x + badge_w, badge_y + badge_h - 8), (badge_x + badge_w - 8, badge_y + badge_h),
        (badge_x + 8, badge_y + badge_h), (badge_x, badge_y + badge_h - 8)
    ], fill=(6, 28, 14, 230), outline=(74, 222, 128, 255), width=2)
    hud_draw.text((badge_x + 14, badge_y + 6), "PUBG", font=gen.get_font(gen.FONT_AGENCY_BOLD, 20), fill=(255, 255, 255, 255))
    hud_draw.text((badge_x + 14, badge_y + 26), "ELITE OP", font=gen.get_font(gen.FONT_AGENCY_BOLD, 17), fill=(74, 222, 128, 240))
    
    # Bottom Banner
    banner_y1 = int(gen.HEIGHT * 0.815)
    banner_y2 = int(gen.HEIGHT * 0.895)
    banner_pts = [
        (32, banner_y1 + 18),
        (gen.WIDTH - 32, banner_y1),
        (gen.WIDTH - 32, banner_y2),
        (32, banner_y2 + 18)
    ]
    hud_draw.polygon(banner_pts, fill=(5, 18, 10, 235))
    hud_draw.line([(32, banner_y1 + 18), (gen.WIDTH - 32, banner_y1)], fill=(74, 222, 128, 255), width=3)
    hud_draw.line([(32, banner_y2 + 18), (gen.WIDTH - 32, banner_y2)], fill=(34, 197, 94, 200), width=2)
    
    name_x = 52
    name_y = banner_y1 + 14
    hud_draw.text((name_x + 2, name_y + 2), name, font=font_name, fill=(0, 0, 0, 240))
    hud_draw.text((name_x, name_y), name, font=font_name, fill=(255, 255, 255, 255))
    
    sub_y = name_y + 54
    hud_draw.text((name_x, sub_y), sub, font=font_name_sub, fill=(187, 247, 208, 220))
    
    # 5 Gold Stars
    star_x = name_x
    star_y = sub_y + 28
    font_star = gen.get_font(gen.FONT_SEGOE_BOLD, 22, gen.FONT_IMPACT)
    for s in range(5):
        hud_draw.text((star_x + s * 22, star_y), "★", font=font_star, fill=(250, 204, 21, 255))
        
    # Standart Badge
    standart_badge_x = gen.WIDTH - 180
    standart_badge_y = banner_y1 + 22
    hud_draw.polygon([
        (standart_badge_x, standart_badge_y + 6),
        (standart_badge_x + 12, standart_badge_y),
        (standart_badge_x + 128, standart_badge_y),
        (standart_badge_x + 128, standart_badge_y + 26),
        (standart_badge_x + 116, standart_badge_y + 32),
        (standart_badge_x, standart_badge_y + 32)
    ], fill=(10, 38, 18, 240), outline=(74, 222, 128, 255), width=2)
    hud_draw.text((standart_badge_x + 18, standart_badge_y + 6), "STANDART", font=font_badge, fill=(187, 247, 208, 255))
    
    # FX Logo
    fx_cx = gen.WIDTH - 84
    fx_cy = banner_y2 + 22
    fx_r = 44
    hud_draw.ellipse([fx_cx - fx_r, fx_cy - fx_r, fx_cx + fx_r, fx_cy + fx_r], fill=(4, 16, 8, 250), outline=(74, 222, 128, 255), width=3)
    hud_draw.ellipse([fx_cx - fx_r + 4, fx_cy - fx_r + 4, fx_cx + fx_r - 4, fx_cy + fx_r - 4], outline=(134, 239, 172, 180), width=1)
    hud_draw.text((fx_cx - 20, fx_cy - 20), "FX", font=font_fx_logo, fill=(255, 255, 255, 255))
    
    # Outer Bevel Frame
    outer_pts = [(16, 16), (gen.WIDTH - 16, 16), (gen.WIDTH - 16, gen.HEIGHT - 16), (16, gen.HEIGHT - 16)]
    hud_draw.polygon(outer_pts, outline=(74, 222, 128, 255), width=5)
    inner_pts = [(24, 24), (gen.WIDTH - 24, 24), (gen.WIDTH - 24, gen.HEIGHT - 24), (24, gen.HEIGHT - 24)]
    hud_draw.polygon(inner_pts, outline=(134, 239, 172, 220), width=2)
    hud_draw.polygon([(10, 10), (32, 10), (10, 32)], fill=(74, 222, 128, 255))
    hud_draw.polygon([(gen.WIDTH - 10, 10), (gen.WIDTH - 32, 10), (gen.WIDTH - 10, 32)], fill=(74, 222, 128, 255))
    hud_draw.polygon([(10, gen.HEIGHT - 10), (32, gen.HEIGHT - 10), (10, gen.HEIGHT - 32)], fill=(74, 222, 128, 255))
    hud_draw.polygon([(gen.WIDTH - 10, gen.HEIGHT - 10), (gen.WIDTH - 32, gen.HEIGHT - 10), (gen.WIDTH - 10, gen.HEIGHT - 32)], fill=(74, 222, 128, 255))
    
    final_card = Image.alpha_composite(card_bg, hud_img)
    final_card.save(output_png_path, "PNG", quality=98)
    return final_card

out3_front = os.path.join(dest_frontend, "card_03.png")
out3_brain = os.path.join(base_brain, "card_03.png")
tuned_card3 = composite_card_tuned(c3, c3['cutout'], out3_front, target_h_ratio=0.76, y_ratio=0.065)
tuned_card3.save(out3_brain, "PNG")
print("Card 3 tuned with visible legs/feet saved!")
