"""Supported GTK3 widgets and foot profiles from the same realm tokens as Qt."""
from .util import out_dir, mix
from .konsole import PAL

ACCENTS=dict(halo='blue',monolith='red',solace='red',vanguard='yellow',atlas='teal',tide='green',observatory='purple')

def build(t):
    c=t['c'];d=out_dir(t,'apps');radius=t['shape']['button'];field=t['shape']['field']
    edge=mix(c['bg'],c['line'],.20);hover=mix(c['bg'],c['accent'],.26)
    css=f'''/* MARTIN OS {t['name']} · GTK3, based on installed Adwaita. */
@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained{'-dark' if t['dark'] else ''}.css");
@define-color theme_bg_color {c['bg']};
@define-color theme_fg_color {c['ink']};
@define-color theme_base_color {c['view']};
@define-color theme_text_color {c['ink']};
@define-color theme_selected_bg_color {c['select']};
@define-color theme_selected_fg_color {c['selectInk']};
@define-color insensitive_fg_color {c['dim']};
@define-color borders {edge};
window, dialog, .background {{background-color:{c['bg']};color:{c['ink']};}}
headerbar, toolbar {{background-image:none;background-color:{c['surface']};color:{c['ink']};border-color:{edge};box-shadow:inset 0 -1px {edge};}}
headerbar {{min-height:40px;padding:8px 12px;}}
button {{background-image:none;background-color:{c['button']};color:{c['ink']};border:1px solid {edge};border-radius:{radius}px;padding:7px 13px;box-shadow:inset 0 1px alpha({c['line']},0.07);text-shadow:none;}}
button:hover {{background-color:{c['surface2']};border-color:{hover};}}
button:active, button:checked {{background-color:{c['select']};color:{c['selectInk']};box-shadow:none;}}
button.suggested-action:not(:disabled) {{background-image:none;box-shadow:none;text-shadow:none;background-color:{c['accent']};color:{c['onAccent']};border-color:{c['accent']};}}
button.destructive-action {{color:{c['neg']};}}
button:disabled:not(.suggested-action):not(.destructive-action), button.suggested-action:disabled {{background-image:none;background-color:{c['surface']};color:{c['dim']};box-shadow:none;}}
entry, spinbutton, textview text {{background-color:{c['view']};color:{c['ink']};}}
entry, spinbutton {{border:1px solid {edge};border-radius:{field}px;box-shadow:none;padding:7px 10px;caret-color:{c['accent']};}}
entry:focus, spinbutton:focus {{border-color:{c['accent']};box-shadow:inset 0 0 0 1px alpha({c['accent']},0.18);}}
*:focus {{outline-color:{c['accent']};outline-style:solid;outline-width:2px;outline-offset:2px;}}
selection, entry selection, textview text selection {{background-color:{c['select']};color:{c['selectInk']};}}
list, treeview, viewport {{background-color:{c['view']};color:{c['ink']};}}
row {{padding:10px 12px;border-bottom:1px solid alpha({c['line']},0.08);}}
row:hover {{background-color:{c['surface2']};}}
row:selected, treeview:selected {{background-color:{c['select']};color:{c['selectInk']};}}
popover, menu {{background-color:{c['surface']};color:{c['ink']};border:1px solid {edge};border-radius:{t['shape']['dialog']}px;}}
menuitem:hover {{background-color:{c['select']};color:{c['selectInk']};}}
separator {{background-color:{edge};min-width:1px;min-height:1px;}}
switch {{background-color:{c['surface2']};border:1px solid {edge};border-radius:16px;}}
switch:checked {{background-color:{c['accent']};border-color:{c['accent']};}}
switch slider {{background-image:none;background-color:{c['ink']};border-radius:12px;box-shadow:0 1px 3px alpha(black,0.20);}}
switch:checked slider {{background-color:{c['onAccent']};}}
check, radio {{background-image:none;background-color:{c['view']};border-color:{edge};color:{c['onAccent']};}}
check:checked, radio:checked {{background-color:{c['accent']};border-color:{c['accent']};}}
scale trough, progressbar trough {{background-color:{c['surface2']};border-color:{edge};border-radius:5px;}}
scale highlight, progressbar progress {{background-image:none;background-color:{c['accent']};border-color:{c['accent']};border-radius:5px;}}
scale slider {{background-image:none;background-color:{c['ink']};border-color:{edge};}}
scrollbar {{background-color:transparent;}}
scrollbar slider {{background-color:alpha({c['dim']},0.5);min-width:5px;min-height:5px;border-radius:8px;}}
scrollbar slider:hover {{background-color:{c['dim']};}}
notebook header {{background-color:{c['surface']};border-color:{edge};}}
notebook tab:checked {{box-shadow:inset 0 -2px {c['accent']};}}
label.dim-label {{color:{c['soft']};}}
tooltip {{background-color:{c['surface']};color:{c['ink']};border:1px solid {edge};border-radius:{t['shape']['tooltip']}px;}}
'''
    (d/'gtk-3.0').mkdir(exist_ok=True);(d/'gtk-3.0/gtk.css').write_text(css)
    color=lambda x:x.lstrip('#')
    lines=['# MARTIN OS · '+t['name'],'[main]',f"font={t['type']['mono']}:size={t['type']['termSize']}",f"pad={18 if not t['dark'] else 14}x{18 if not t['dark'] else 14}",f"initial-color-theme={'dark' if t['dark'] else 'light'}",'','[cursor]','style=beam','blink=no']
    for group in ['colors-dark','colors-light']:
        lines += ['',f'[{group}]',f"background={color(c['view'])}",f"foreground={color(c['ink'])}",f"selection-background={color(c['select'])}",f"selection-foreground={color(c['selectInk'])}",f"cursor={color(c['onAccent'])} {color(c['accent'])}",f"search-box-match={color(c['onAccent'])} {color(c['accent'])}",f"search-box-no-match={color(c['onAccent'])} {color(c['neg'])}",f"urls={color(c['accent'])}"]
        for i,p in enumerate(PAL[t['id']]):
            lines.append(f'regular{i}={color(p)}');lines.append(f"bright{i}={color(mix(p,'#ffffff' if t['dark'] else '#000000',.2))}")
    (d/'foot.ini').write_text('\n'.join(lines)+'\n')
    return d
