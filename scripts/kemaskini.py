#!/usr/bin/env python3
"""Ambil data cuaca MET Malaysia dan aras air JPS untuk Negeri Melaka, simpan dalam folder data/.

Dijalankan oleh GitHub Actions setiap 15 minit (lihat .github/workflows/kemaskini.yml).
Boleh juga dijalankan sendiri:  python scripts/kemaskini.py

Fail yang dihasilkan:
  data/cuaca.json        ramalan 7 hari (14 lokasi Melaka) + amaran MET
  data/aras_air.json     aras air semua stesen JPS Melaka + status
  data/aras_air.csv      salinan CSV
  data/aras_air.xlsx     salinan Excel
  data/hujan.json        hujan semua stesen JPS Melaka (1 jam, sejak tengah malam, 6 hari lepas)
  data/hujan.csv / hujan.xlsx

Koordinat stesen diambil sendiri daripada senarai stesen JPS (latestreadingstrendabc.json),
jadi stesen baharu akan terus muncul di peta. scripts/stesen_aras_air.json hanya sandaran.
"""
import csv
import datetime as dt
import json
import pathlib
import re
import sys
import time

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

AKAR = pathlib.Path(__file__).resolve().parent.parent
DATA = AKAR / 'data'
MYT = dt.timezone(dt.timedelta(hours=8))

MET = 'https://api.data.gov.my/weather'
# Semua lokasi ramalan MET bagi Negeri Melaka (1 negeri, 3 daerah, 10 bandar)
LOKASI_MET = ['St012', 'Ds075', 'Ds078', 'Ds079', 'Tn111', 'Tn112', 'Tn113', 'Tn115', 'Tn118',
              'Tn119', 'Tn120', 'Tn122', 'Tn163', 'Tn165']
JPS = ('https://publicinfobanjir.water.gov.my/index.php/aras-air/data-paras-air/aras-air-data/'
       '?state=MLK&district=ALL&station=ALL')
JPS_HUJAN = ('https://publicinfobanjir.water.gov.my/wp-content/themes/shapely/agency/searchresultrainfall.php'
             '?state=MLK&district=ALL&station=ALL&language=1')
JPS_STESEN = 'https://publicinfobanjir.water.gov.my/wp-content/themes/enlighten/data/latestreadingstrendabc.json'
STATUS = ['Normal', 'Waspada', 'Amaran', 'Bahaya']
# Kategori hujan 1 jam (mm) ikut amalan JPS
KAT_HUJAN = [(0, 'Tiada hujan'), (10, 'Ringan'), (30, 'Sederhana'), (60, 'Lebat'), (float('inf'), 'Sangat lebat')]

sesi = requests.Session()
sesi.headers['User-Agent'] = 'Mozilla/5.0 (dashboard cuaca Melaka; GitHub Actions)'


def ambil(url, jenis='json', cubaan=3):
    for n in range(cubaan):
        try:
            r = sesi.get(url, timeout=60)
            r.raise_for_status()
            return r.json() if jenis == 'json' else r.text
        except Exception as e:  # cuba semula jika rangkaian tersangkut
            print(f'  cubaan {n + 1} gagal: {url} ({e})')
            if n + 1 < cubaan:
                time.sleep(10 * (n + 1))
    raise RuntimeError(f'Gagal mengambil {url}')


def nombor(v):
    try:
        return float(str(v).replace(',', '').strip())
    except ValueError:
        return None


def nombor_hujan(v):
    x = nombor(v)
    return None if x is None or x < 0 else x  # -9999 = tiada bacaan


_KOORD_JPS = None


def koordinat_jps():
    """{id graf stesen: (lat, lon)} daripada senarai stesen JPS. Kosong jika gagal."""
    global _KOORD_JPS
    if _KOORD_JPS is None:
        _KOORD_JPS = {}
        try:
            for x in ambil(JPS_STESEN, cubaan=2):
                lat, lon = nombor(x.get('c')), nombor(x.get('d'))
                if lat and lon:
                    _KOORD_JPS[str(x.get('a'))] = (lat, lon)
        except Exception as e:
            print(f'   [Amaran] senarai koordinat JPS tidak dapat diambil: {e}')
    return _KOORD_JPS


def id_graf(html):
    m = re.search(r'stationid=([^\'"&>]+)', html)
    return m.group(1) if m else None


def kemaskini_cuaca():
    print('1. Ramalan & amaran MET (data.gov.my)...')
    semua = ambil(f'{MET}/forecast/')
    ramalan = [r for r in semua if (r.get('location') or {}).get('location_id') in LOKASI_MET]
    time.sleep(2)
    amaran = ambil(f'{MET}/warning/')
    print(f'   {len(ramalan)} rekod ramalan, {len(amaran)} amaran')
    return {'ramalan': ramalan, 'amaran': amaran}


def kemaskini_aras_air():
    print('2. Aras air JPS (publicinfobanjir.water.gov.my)...')
    koord = json.loads((AKAR / 'scripts' / 'stesen_aras_air.json').read_text(encoding='utf-8'))['stesen']
    sup = BeautifulSoup(ambil(JPS, 'text'), 'html.parser')
    stesen = []
    kj = koordinat_jps()
    for tr in sup.find_all('tr'):
        c = [td.get_text(strip=True).replace('\xa0', '') for td in tr.find_all('td')]
        if len(c) < 12 or not re.fullmatch(r'\w{6,12}', c[1]):
            continue
        aras, normal, waspada, amaran, bahaya = (nombor(x) for x in c[7:12])
        st = 0
        if aras is not None:
            if bahaya and aras >= bahaya:
                st = 3
            elif amaran and aras >= amaran:
                st = 2
            elif waspada and aras >= waspada:
                st = 1
        k = koord.get(c[1], {})
        g = id_graf(str(tr))
        if g in kj:  # koordinat rasmi JPS diutamakan
            k = {'ll': list(kj[g])}
        stesen.append({
            'id': c[1], 'nama': c[2], 'daerah': c[3], 'lembangan': c[4], 'sub_lembangan': c[5],
            'kemaskini': c[6], 'aras': aras, 'normal': normal, 'waspada': waspada, 'amaran': amaran,
            'bahaya': bahaya, 'status': st, 'status_teks': STATUS[st],
            'lat': k['ll'][0] if k else None, 'lon': k['ll'][1] if k else None,
            'koordinat_anggaran': bool(k.get('anggaran')),
        })
    if not stesen:
        raise RuntimeError('Jadual aras air JPS kosong atau formatnya berubah')
    tiada = [s['id'] for s in stesen if s['lat'] is None]
    print(f'   {len(stesen)} stesen' + (f'; tiada koordinat: {", ".join(tiada)}' if tiada else ''))
    return stesen


def kemaskini_hujan():
    print('3. Hujan JPS (publicinfobanjir.water.gov.my)...')
    html = ambil(JPS_HUJAN, 'text')
    # HTML jadual JPS tidak lengkap (<td> di luar <tr>), jadi dipecah ikut sel "No"
    tarikh = re.findall(r'>(\d{2}/\d{2}/\d{4})</th>', html)[:6]
    kj = koordinat_jps()
    teks = lambda x: re.sub(r'<[^>]+>', '', x).replace('&nbsp;', ' ').strip()
    stesen = []
    for bah in html.split("<td data-th='No'>")[1:]:
        sel = re.findall(r'<td[^>]*>(.*?)</td>', '<td>' + bah, re.S)
        if len(sel) < 13:
            continue
        c = [teks(x) for x in sel[:13]]
        g = id_graf(bah)
        ll = kj.get(g) or kj.get(c[1]) or kj.get(c[1] + '_')
        harian = [nombor_hujan(x) for x in c[5:11]]
        satu_jam = nombor_hujan(c[12])
        kat = next(n for had, n in KAT_HUJAN if (satu_jam or 0) <= had) if satu_jam is not None else 'Tiada bacaan'
        stesen.append({
            'id': c[1], 'nama': c[2], 'daerah': c[3], 'kemaskini': c[4],
            'satu_jam': satu_jam, 'sejak_tengah_malam': nombor_hujan(c[11]),
            'harian': dict(zip(tarikh, harian)), 'kategori': kat,
            'lat': ll[0] if ll else None, 'lon': ll[1] if ll else None,
        })
    if not stesen:
        raise RuntimeError('Jadual hujan JPS kosong atau formatnya berubah')
    tiada = [s['id'] for s in stesen if s['lat'] is None]
    print(f'   {len(stesen)} stesen hujan' + (f'; tiada koordinat: {", ".join(tiada)}' if tiada else ''))
    return {'tarikh': tarikh, 'stesen': stesen}


def simpan_hujan(h):
    lajur = ['id', 'nama', 'daerah', 'kemaskini', 'satu_jam', 'sejak_tengah_malam', 'kategori'] + h['tarikh'] + ['lat', 'lon']
    baris = [[s['id'], s['nama'], s['daerah'], s['kemaskini'], s['satu_jam'], s['sejak_tengah_malam'], s['kategori']]
             + [s['harian'].get(t) for t in h['tarikh']] + [s['lat'], s['lon']] for s in h['stesen']]
    with open(DATA / 'hujan.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(lajur)
        w.writerows(baris)
    wb = Workbook()
    ws = wb.active
    ws.title = 'Hujan Melaka'
    ws.append(lajur)
    for b in baris:
        ws.append(b)
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.column_dimensions['B'].width = 40
    wb.save(DATA / 'hujan.xlsx')


def simpan_jadual(stesen):
    lajur = ['id', 'nama', 'daerah', 'lembangan', 'sub_lembangan', 'kemaskini', 'aras', 'normal',
             'waspada', 'amaran', 'bahaya', 'status', 'status_teks', 'lat', 'lon']
    with open(DATA / 'aras_air.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=lajur, extrasaction='ignore')
        w.writeheader()
        w.writerows(stesen)
    wb = Workbook()
    ws = wb.active
    ws.title = 'Aras air Melaka'
    ws.append(lajur)
    for s in stesen:
        ws.append([s.get(k) for k in lajur])
    warna = ['C6EFCE', 'FFEB9C', 'F8CBAD', 'FFC7CE']
    for i, s in enumerate(stesen, start=2):
        ws.cell(i, lajur.index('status_teks') + 1).fill = PatternFill('solid', fgColor=warna[s['status']])
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, lebar in zip('ABCDEFGHIJKLMNO', [12, 44, 14, 24, 20, 17, 8, 8, 9, 8, 8, 7, 11, 10, 10]):
        ws.column_dimensions[col].width = lebar
    wb.save(DATA / 'aras_air.xlsx')


def tulis(nama, obj):
    (DATA / nama).write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def main():
    DATA.mkdir(exist_ok=True)
    masa = dt.datetime.now(MYT).isoformat(timespec='seconds')
    gagal = 0
    try:
        tulis('cuaca.json', {'masa': masa, **kemaskini_cuaca()})
    except Exception as e:
        gagal += 1
        print(f'   [Ralat MET] {e}')
    try:
        stesen = kemaskini_aras_air()
        tulis('aras_air.json', {'masa': masa, 'sumber': 'JPS publicinfobanjir.water.gov.my', 'stesen': stesen})
        simpan_jadual(stesen)
    except Exception as e:
        gagal += 1
        print(f'   [Ralat JPS] {e}')
    try:
        h = kemaskini_hujan()
        tulis('hujan.json', {'masa': masa, 'sumber': 'JPS publicinfobanjir.water.gov.my', **h})
        simpan_hujan(h)
    except Exception as e:
        gagal += 1
        print(f'   [Ralat hujan JPS] {e}')
    print('Selesai.' if not gagal else f'Selesai dengan {gagal} ralat (data lama dikekalkan).')
    return 1 if gagal == 3 else 0


if __name__ == '__main__':
    sys.exit(main())
