import os, re, json, shutil
from kivy.app import App
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.utils import platform
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.popup import Popup
from kivy.uix.image import Image

FOLDER = "/sdcard/Download" if platform == "android" else os.path.expanduser("~/Downloads")
TAG = re.compile(r"<(/?)([\w:.-]+)([^>]*?)(/?)>")
XP = [0,100,380,770,1300,2150,3300,4800,6900,10000,15000]
CATS = {"Fish":-4,"Seeds":-74,"Cooking":-7,"Minerals":-2,"Crafting":-8}
OVR = {"388":-16,"709":-16,"390":-2,"382":-15,"378":-15,"380":-15,"384":-15,"386":-15}
ITEM = ('<Item xsi:type="Object"><isLostItem>false</isLostItem><category>{c}</category><hasBeenInInventory>true</hasBeenInInventory><name>{n}</name><parentSheetIndex>{i}</parentSheetIndex><itemId>{i}</itemId><specialItem>false</specialItem><isRecipe>false</isRecipe><quality>0</quality><stack>{a}</stack><SpecialVariable>0</SpecialVariable><tileLocation><X>0</X><Y>0</Y></tileLocation><owner>0</owner><type>{t}</type><canBeSetDown>true</canBeSetDown><canBeGrabbed>true</canBeGrabbed><isSpawnedObject>false</isSpawnedObject><questItem>false</questItem><isOn>true</isOn><fragility>0</fragility><price>0</price><edibility>-300</edibility><bigCraftable>false</bigCraftable><setOutdoors>false</setOutdoors><setIndoors>false</setIndoors><readyForHarvest>false</readyForHarvest><showNextIndex>false</showNextIndex><flipped>false</flipped><isLamp>false</isLamp><minutesUntilReady>0</minutesUntilReady><boundingBox><X>0</X><Y>0</Y><Width>0</Width><Height>0</Height><Location><X>0</X><Y>0</Y></Location><Size><X>0</X><Y>0</Y></Size></boundingBox><scale><X>0</X><Y>0</Y></scale><uses>0</uses><destroyOvernight>false</destroyOvernight></Item>')

class Node:
    def __init__(s, tag, start, end):
        s.tag, s.start, s.a, s.b, s.kids, s.nil = tag, start, end, end, [], False
    def kid(s, tag):
        return next((k for k in s.kids if k.tag == tag), None)

def parse(src):
    top = Node("#", 0, 0); stack = [top]
    for m in TAG.finditer(src):
        if m[1]:
            stack.pop().b = m.start()
        else:
            n = Node(m[2], m.start(), m.end())
            stack[-1].kids.append(n)
            if m[4]: n.nil = True
            else: stack.append(n)
    return top.kids[0]

def unesc(t): return t.replace("&lt;","<").replace("&gt;",">").replace("&amp;","&")
def esc(t): return t.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

def label(text, h=40):
    w = Label(text=text, size_hint_y=None, height=dp(h), halign="left", valign="middle")
    w.bind(size=lambda i, v: setattr(i, "text_size", v))
    return w

def button(text, fn):
    return Button(text=text, size_hint_y=None, height=dp(48), on_release=lambda *_: fn())

def popup(title, text):
    Popup(title=title, content=label(text, 300), size_hint=(.9, .7)).open()

class Editor(App):
    def build(self):
        Window.softinput_mode = "below_target"
        with open(os.path.join(os.path.dirname(__file__), "items.json"), encoding="utf-8") as f:
            self.items = json.load(f)
        self.text = self.path = None
        root = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
        self.tabs = BoxLayout(size_hint_y=None, height=dp(48))
        for t in ["Open","Quick","Skills","Bag","Friends","World"]:
            self.tabs.add_widget(Button(text=t, on_release=lambda b: self.show(b.text)))
        self.body = GridLayout(cols=1, size_hint_y=None, spacing=dp(4))
        self.body.bind(minimum_height=self.body.setter("height"))
        scroll = ScrollView(); scroll.add_widget(self.body)
        for w in (self.tabs, scroll, button("Save edited file", self.review)):
            root.add_widget(w)
        self.show("Open")
        return root

    def allowed(self):
        if platform != "android": return True
        from jnius import autoclass
        if autoclass("android.os.Build$VERSION").SDK_INT < 30:
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.READ_EXTERNAL_STORAGE, Permission.WRITE_EXTERNAL_STORAGE])
            return True
        if autoclass("android.os.Environment").isExternalStorageManager(): return True
        act = autoclass("org.kivy.android.PythonActivity").mActivity
        uri = autoclass("android.net.Uri").parse("package:" + act.getPackageName())
        act.startActivity(autoclass("android.content.Intent")(
            "android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION", uri))
        return False

    def files(self):
        if not self.allowed():
            return popup("Permission", "Turn on file access, come back, then tap Open.")
        self.body.add_widget(label("Choose your main save file in Download:"))
        pic = os.path.join(os.path.dirname(__file__), "save-folder.jpg")
        self.body.add_widget(Image(source=pic, size_hint_y=None, height=dp(360)))
        try: names = sorted(os.listdir(FOLDER))
        except OSError as e: return popup("Error", str(e))
        for n in names:
            p = os.path.join(FOLDER, n)
            if os.path.isfile(p) and "." not in n and not re.search("SaveGameInfo|_old|_SVEMERG", n):
                self.body.add_widget(button(n, lambda p=p: self.load(p)))

    def load(self, path):
        try:
            with open(path, encoding="utf-8", newline="") as f: text = f.read()
            root = parse(text)
            player = root.kid("player")
            if not player: raise ValueError("Not a main save file.")
        except Exception as e:
            return popup("Could not open", str(e))
        self.path, self.text, self.root_node, self.player = path, text, root, player
        self.edits, self.adds, self.names = {}, {}, {}
        self.show("Quick")

    def get(self, n):
        return self.edits.get(n, unesc(self.text[n.a:n.b]))

    def put(self, n, v):
        if v == unesc(self.text[n.a:n.b]): self.edits.pop(n, None)
        else: self.edits[n] = v

    def field(self, n, name, lo=None, hi=None, after=None):
        if n is None or n.nil: return
        self.names[n] = name
        old = unesc(self.text[n.a:n.b])
        self.body.add_widget(label(name, 32))
        if old in ("true","false"):
            w = Spinner(text=self.get(n), values=("true","false"))
        else:
            w = TextInput(text=self.get(n), multiline=False)
        w.size_hint_y, w.height = None, dp(46)
        def changed(_, v):
            if lo is not None:
                try: x = float(v)
                except ValueError: return self.put(n, old)
                x = min(max(x, lo), hi)
                v = str(int(x)) if x.is_integer() else str(x)
            self.put(n, v)
            if after: after(v)
        w.bind(text=changed)
        self.body.add_widget(w)

    def show(self, tab):
        self.body.clear_widgets()
        if tab == "Open": return self.files()
        if self.text is None: return self.body.add_widget(label("Open a save first."))
        p, r = self.player, self.root_node
        if tab == "Quick":
            for tag, name, lo, hi in [("money","Gold",0,2e9),("maxStamina","Max energy",1,2000),
                    ("maxHealth","Max health",1,2000),("maxItems","Backpack slots (12, 24, 36)",12,36),
                    ("clubCoins","Casino coins",0,1e9),("qiGems","Qi gems",0,10000),
                    ("name","Farmer name",None,None),("farmName","Farm name",None,None),
                    ("favoriteThing","Favorite thing",None,None)]:
                self.field(p.kid(tag), name, lo, hi)
        elif tab == "Skills":
            xp = p.kid("experiencePoints")
            for i, s in enumerate(["Farming","Fishing","Foraging","Mining","Combat","Luck"]):
                def sync(v, i=i):
                    if xp and v.isdigit() and i < len(xp.kids):
                        self.put(xp.kids[i], str(XP[int(v)]))
                        self.names[xp.kids[i]] = "Skill XP " + str(i + 1)
                self.field(p.kid(s.lower() + "Level"), s + " level (0-10)", 0, 10, sync)
        elif tab == "Bag":
            self.bag()
        elif tab == "Friends":
            data = p.kid("friendshipData")
            for it in (data.kids if data else []):
                key = it.kid("key").kid("string")
                fr = it.kid("value").kid("Friendship")
                self.field(fr.kid("Points"), self.get(key) + " points (250 = 1 heart)", 0, 3500)
        elif tab == "World":
            for tag, name, lo, hi in [("currentSeason","Season (spring, summer, fall, winter)",None,None),
                    ("dayOfMonth","Day",1,28),("year","Year",1,999),("dailyLuck","Luck",-0.1,0.1),
                    ("isRaining","Raining",None,None),("goldenWalnuts","Golden walnuts",0,130)]:
                self.field(r.kid(tag), name, lo, hi)

    def bag(self):
        slots = self.player.kid("items").kids
        for i, it in enumerate(slots, 1):
            if it in self.adds:
                self.body.add_widget(label(f"Slot {i}: NEW {self.adds[it][0]}"))
            elif not it.nil and it.kid("name"):
                name = self.get(it.kid("name"))
                self.field(it.kid("stack"), f"{i}. {name}: amount", 1, 999)
                self.field(it.kid("quality"), f"{i}. {name}: quality (0, 1, 2, 4)", 0, 4)
        search = TextInput(hint_text="Search item to add", multiline=False, size_hint_y=None, height=dp(46))
        amount = TextInput(text="1", input_filter="int", multiline=False, size_hint_y=None, height=dp(46))
        found = GridLayout(cols=1, size_hint_y=None)
        found.bind(minimum_height=found.setter("height"))
        def add(x):
            free = next((s for s in slots if s.nil and s not in self.adds), None)
            if not free: return popup("Backpack full", "Free a slot in the game first.")
            n = min(max(int(amount.text or 1), 1), 999)
            xml = ITEM.format(c=OVR.get(x["id"], CATS.get(x["type"], 0)), n=esc(x["name"]),
                              i=x["id"], a=n, t=x["type"])
            self.adds[free] = (f'{x["name"]} x{n}', xml)
            self.show("Bag")
        def find(_, q):
            found.clear_widgets()
            if len(q) < 2: return
            for x in [x for x in self.items if q.lower() in x["name"].lower()][:20]:
                found.add_widget(button("Add " + x["name"], lambda x=x: add(x)))
        search.bind(text=find)
        for w in (label("Add item (type amount, then search)"), amount, search, found):
            self.body.add_widget(w)

    def review(self):
        if self.text is None or not (self.edits or self.adds):
            return popup("Nothing to save", "No changes yet.")
        lines = [f"{self.names.get(n, n.tag)}: {unesc(self.text[n.a:n.b])} -> {v}" for n, v in self.edits.items()]
        lines += ["New: " + a[0] for a in self.adds.values()]
        box = BoxLayout(orientation="vertical")
        box.add_widget(label("\n".join(lines[:15]), 320))
        pop = Popup(title="Close the game, then confirm", content=box, size_hint=(.95, .8))
        box.add_widget(button("Save", lambda: (pop.dismiss(), self.save())))
        box.add_widget(button("Cancel", pop.dismiss))
        pop.open()

    def save(self):
        changes = [(n.a, n.b, esc(v)) for n, v in self.edits.items()]
        changes += [(n.start, n.a, a[1]) for n, a in self.adds.items()]
        out = self.text
        for a, b, t in sorted(changes, reverse=True):
            out = out[:a] + t + out[b:]
        try:
            if not os.path.exists(self.path + ".bak"):
                shutil.copy(self.path, self.path + ".bak")
            with open(self.path, "w", encoding="utf-8", newline="") as f: f.write(out)
        except OSError as e:
            return popup("Save failed", str(e))
        self.load(self.path)
        popup("Saved", "Copy the file back to your save folder.\nThe original is kept as .bak in Download.")

Editor().run()
