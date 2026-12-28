import threading
from datetime import datetime
import requests
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

FIREBASE_URL = "https://stok-takip-8bb3f-default-rtdb.firebaseio.com"
Window.clearcolor = (0.06, 0.09, 0.16, 1)

def fmt_num(val):
    if not val or float(val) == 0:
        return ""
    f = float(val)
    return str(int(f)) if f.is_integer() else f"{f:.2f}".rstrip("0").rstrip(".")

class UrunSatiri(BoxLayout):
    def __init__(self, urun, app_ref, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, height=96, padding=[8, 6], spacing=4, **kwargs)
        self.urun = urun
        self.app_ref = app_ref
        self.uid = urun["id"]

        dolu = (urun.get("kasa", 0) > 0 or urun.get("kg", 0) > 0 or urun.get("adet", 0) > 0)
        with self.canvas.before:
            Color(0.09, 0.16, 0.30, 1) if dolu else Color(0.12, 0.16, 0.23, 1)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._guncelle_bg, size=self._guncelle_bg)

        ust = BoxLayout(size_hint_y=None, height=28)
        lbl_ad = Label(
            text=f"[b]{urun['ad']}[/b]", markup=True, halign="left", valign="middle",
            color=(0.97, 0.98, 0.99, 1), font_size="14sp"
        )
        lbl_ad.bind(size=lbl_ad.setter("text_size"))
        ust.add_widget(lbl_ad)

        meta_txt = f"{urun.get('guncelleyen', '')} {urun.get('guncelleme_zamani', '')}".strip()
        lbl_meta = Label(
            text=meta_txt, size_hint_x=None, width=115, halign="right", valign="middle",
            color=(0.58, 0.64, 0.72, 1), font_size="11sp"
        )
        lbl_meta.bind(size=lbl_meta.setter("text_size"))
        ust.add_widget(lbl_meta)
        self.add_widget(ust)

        giris_satir = BoxLayout(spacing=8, size_hint_y=None, height=44)
        self.inputs = {}
        for etiket, alan in [("KASA", "kasa"), ("KG", "kg"), ("ADET", "adet")]:
            kutu = BoxLayout(spacing=4)
            kutu.add_widget(Label(text=etiket, size_hint_x=None, width=42, font_size="11sp", bold=True, color=(0.58, 0.64, 0.72, 1)))
            ti = TextInput(
                text=fmt_num(urun.get(alan, 0)),
                multiline=False,
                input_filter="float",
                halign="center",
                font_size="15sp",
                background_color=(0.08, 0.33, 0.18, 1) if urun.get(alan, 0) > 0 else (0.06, 0.09, 0.16, 1),
                foreground_color=(1, 1, 1, 1),
                cursor_color=(0.22, 0.74, 0.97, 1)
            )
            ti.bind(focus=self._odak_degisti)
            self.inputs[alan] = ti
            kutu.add_widget(ti)
            giris_satir.add_widget(kutu)

        self.add_widget(giris_satir)

    def _guncelle_bg(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

    def _odak_degisti(self, instance, focused):
        if focused:
            self.app_ref.aktif_duzenlenen_id = self.uid
        else:
            self.app_ref.aktif_duzenlenen_id = None
            self.kaydet()

    def kaydet(self):
        try:
            kasa = float(self.inputs["kasa"].text or 0)
            kg = float(self.inputs["kg"].text or 0)
            adet = float(self.inputs["adet"].text or 0)
        except ValueError:
            return
        self.app_ref.veriyi_buluta_gonder(self.uid, kasa, kg, adet)

class TumbulStokApp(App):
    def build(self):
        self.title = "TÜMBÜL STOK - İBSOFT"
        self.tum_urunler = []
        self.aktif_kategori = "TUMU"
        self.aktif_duzenlenen_id = None

        ana = BoxLayout(orientation="vertical", padding=8, spacing=6)

        baslik = BoxLayout(orientation="vertical", size_hint_y=None, height=52)
        baslik.add_widget(Label(text="[b]TÜMBÜL SEBZE MEYVE • CANLI STOK[/b]", markup=True, font_size="16sp", color=(0.29, 0.87, 0.50, 1)))
        self.lbl_durum = Label(text="Buluta bağlanılıyor...", font_size="11sp", color=(0.22, 0.74, 0.97, 1))
        baslik.add_widget(self.lbl_durum)
        ana.add_widget(baslik)

        ust_giris = BoxLayout(size_hint_y=None, height=42, spacing=6)
        self.txt_kisi = TextInput(hint_text="Adınız (Örn: Depocu)", multiline=False, size_hint_x=0.42, font_size="13sp")
        self.txt_ara = TextInput(hint_text="Ürün Ara...", multiline=False, size_hint_x=0.58, font_size="14sp")
        self.txt_ara.bind(text=lambda *a: self.listeyi_ciz())
        ust_giris.add_widget(self.txt_kisi)
        ust_giris.add_widget(self.txt_ara)
        ana.add_widget(ust_giris)

        kat_bar = BoxLayout(size_hint_y=None, height=40, spacing=4)
        self.kat_butonlari = {}
        for ad, kod in [("TÜMÜ", "TUMU"), ("SEBZE", "SEBZELER"), ("MARUL", "MARULLAR"), ("MEYVE", "MEYVELER")]:
            btn = Button(text=ad, font_size="12sp", bold=True, background_normal="", background_color=(0.09, 0.64, 0.29, 1) if kod == "TUMU" else (0.20, 0.25, 0.33, 1))
            btn.bind(on_release=lambda b, k=kod: self.kategori_sec(k))
            self.kat_butonlari[kod] = btn
            kat_bar.add_widget(btn)
        ana.add_widget(kat_bar)

        self.scroll = ScrollView()
        self.liste_kutu = BoxLayout(orientation="vertical", size_hint_y=None, spacing=6)
        self.liste_kutu.bind(minimum_height=self.liste_kutu.setter("height"))
        self.scroll.add_widget(self.liste_kutu)
        ana.add_widget(self.scroll)

        ana.add_widget(Label(text="[b][i]İBSOFT • DESIGNED BY İBRAHİM[/i][/b]", markup=True, size_hint_y=None, height=24, font_size="11sp", color=(0.22, 0.74, 0.97, 1)))

        self.buluttan_cek()
        Clock.schedule_interval(lambda dt: self.buluttan_cek(), 4)
        return ana

    def kategori_sec(self, kod):
        self.aktif_kategori = kod
        for k, b in self.kat_butonlari.items():
            b.background_color = (0.09, 0.64, 0.29, 1) if k == kod else (0.20, 0.25, 0.33, 1)
        self.listeyi_ciz()

    def listeyi_ciz(self):
        self.liste_kutu.clear_widgets()
        q = self.txt_ara.text.strip().upper().replace("İ", "I")
        son_alt = None

        for u in self.tum_urunler:
            if self.aktif_kategori != "TUMU" and u.get("kategori") != self.aktif_kategori:
                continue
            ad_norm = u.get("ad", "").upper().replace("İ", "I")
            if q and q not in ad_norm:
                continue

            if u.get("alt_baslik") != son_alt:
                son_alt = u.get("alt_baslik")
                self.liste_kutu.add_widget(Label(
                    text=f"[b]--- {son_alt} ---[/b]", markup=True, size_hint_y=None, height=28,
                    font_size="12sp", color=(0.22, 0.74, 0.97, 1)
                ))

            self.liste_kutu.add_widget(UrunSatiri(u, self))

    def buluttan_cek(self):
        if self.aktif_duzenlenen_id is not None:
            return
        def _is():
            try:
                r = requests.get(f"{FIREBASE_URL}/stok_urunler.json", timeout=6)
                if r.status_code == 200 and r.json():
                    veri = r.json()
                    liste = [v for v in veri.values() if isinstance(v, dict) and "id" in v]
                    liste.sort(key=lambda x: (x.get("kategori", ""), x.get("sira", 0)))
                    Clock.schedule_once(lambda dt: self._veri_guncelle_ui(liste, True))
                else:
                    Clock.schedule_once(lambda dt: setattr(self.lbl_durum, "text", "Bulut boş - PC programını açın"))
            except Exception:
                Clock.schedule_once(lambda dt: setattr(self.lbl_durum, "text", "Bağlantı bekleniyor..."))
        threading.Thread(target=_is, daemon=True).start()

    def _veri_guncelle_ui(self, yeni_liste, bagli):
        self.lbl_durum.text = "Canlı Bulut Bağlantısı Aktif" if bagli else "Bağlantı Hatası"
        if yeni_liste != self.tum_urunler and self.aktif_duzenlenen_id is None:
            self.tum_urunler = yeni_liste
            self.listeyi_ciz()

    def veriyi_buluta_gonder(self, uid, kasa, kg, adet):
        kisi = self.txt_kisi.text.strip() or "Depocu"
        zaman = datetime.now().strftime("%H:%M")
        def _is():
            try:
                requests.patch(
                    f"{FIREBASE_URL}/stok_urunler/{uid}.json",
                    json={"kasa": kasa, "kg": kg, "adet": adet, "guncelleyen": kisi, "guncelleme_zamani": zaman},
                    timeout=6
                )
                Clock.schedule_once(lambda dt: setattr(self.lbl_durum, "text", f"Kaydedildi ({zaman})"))
            except Exception:
                Clock.schedule_once(lambda dt: setattr(self.lbl_durum, "text", "Kaydetme hatası!"))
        threading.Thread(target=_is, daemon=True).start()

if __name__ == "__main__":
    TumbulStokApp().run()


