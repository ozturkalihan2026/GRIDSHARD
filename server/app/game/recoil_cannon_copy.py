"""Player-facing copy only; importing this file never admits the planned card."""
DESCRIPTION_TR = 'Güçlü tek doğrudan atış yapar; her gerçek atış kendi CAN’ını aşındırır, en az 1 CAN kalır.'
DESCRIPTION_EN = 'Fires one powerful direct shot; each actual shot wears down its own HP, leaving at least 1 HP.'
ROLE_EN = 'Heavy shot with self HP cost'


def catalog_copy():
    return dict(description_tr=DESCRIPTION_TR, description_en=DESCRIPTION_EN,
                strategic_role_en=ROLE_EN, effect_lines=[DESCRIPTION_TR], effect_lines_en=[DESCRIPTION_EN],
                signature_mechanic_en='Recoil',
                telegraph_en='One heavy projectile and a sliding recoil carriage.',
                counterplay_en='EMP stops firing; shields, armor and Phase counter its damage. Destroy the worn body with normal attacks.')
