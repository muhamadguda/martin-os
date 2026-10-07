"""Real installed GTK3/GTK4 widgets; only an isolated QA display may launch this."""
import os,sys,gi
assert os.environ.get('XDG_RUNTIME_DIR','').startswith('/tmp/mqa-')
major=sys.argv[1];gi.require_version('Gtk',major+'.0')
from gi.repository import Gtk,GLib
if major=='4':
 gi.require_version('Adw','1');from gi.repository import Adw;Adw.init()
app=Gtk.Application(application_id='org.martin.AppearanceQA')
def activate(app):
 w=Gtk.ApplicationWindow(application=app,title='Martin OS · native GTK'+major);w.set_default_size(640,610)
 box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=16)
 for edge in ('top','bottom','start','end'):getattr(box,'set_margin_'+edge)(24)
 if major=='3':w.add(box)
 else:w.set_child(box)
 def add(widget):
  if major=='3':box.pack_start(widget,False,False,0)
  else:box.append(widget)
 title=Gtk.Label(label='A considered workspace',xalign=0)
 if major=='3':title.set_markup('<span size="22000">A considered workspace</span>')
 else:title.add_css_class('title-1')
 add(title);add(Gtk.Label(label='Native GTK'+major+' · supported system appearance',xalign=0))
 entry=Gtk.Entry(text='A clear place to begin');add(entry)
 buttons=Gtk.Box(spacing=12)
 for text in ('Create task','Preview','Waiting'):
  b=Gtk.Button(label=text);b.set_sensitive(text!='Waiting')
  if text=='Create task':
   if major=='3':b.get_style_context().add_class('suggested-action')
   else:b.add_css_class('suggested-action')
  if major=='3':buttons.pack_start(b,True,True,0)
  else:buttons.append(b)
 add(buttons)
 row=Gtk.Box(spacing=12)
 label=Gtk.Label(label='Remember this workspace');switch=Gtk.Switch(active=True)
 if major=='3':row.pack_start(label,True,True,0);row.pack_end(switch,False,False,0)
 else:row.append(label);row.append(switch)
 add(row);lst=Gtk.ListBox()
 for text in ('Agent activity','Mission results','Saved routines'):
  l=Gtk.Label(label=text,xalign=0);l.set_margin_top(12);l.set_margin_bottom(12);l.set_margin_start(12)
  if major=='3':lst.add(l)
  else:lst.append(l)
 lst.select_row(lst.get_row_at_index(1));add(lst)
 scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1);scale.set_value(62);add(scale);add(Gtk.ProgressBar(fraction=.68))
 if major=='3':w.show_all()
 else:w.present()
 entry.grab_focus()
 def report():
  settings=Gtk.Settings.get_default();print('GTK'+major,settings.get_property('gtk-theme-name'),settings.get_property('gtk-font-name'),settings.get_property('gtk-application-prefer-dark-theme'),flush=True)
  if major=='4':
   manager=Adw.StyleManager.get_default();print('Adwaita dark',manager.get_dark(),'accent',manager.get_accent_color_rgba().to_string()+' category '+str(int(manager.get_accent_color())),flush=True)
  return False
 GLib.timeout_add(500,report)
app.connect('activate',activate);app.run([])
