from flask import Flask, render_template, request, redirect, url_for, session
import pandas as pd
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = 'kgb_bppp_ambon'

DATA_FILE = 'data/data_kgb.xlsx'
RUNTIME_FILE = 'data/data_kgb_runtime.xlsx'
GAJI_FILE = 'data/tabel_gaji.xlsx'


# ========================
# HELPER
# ========================
def load_data():

    if os.path.exists(RUNTIME_FILE):
        return pd.read_excel(RUNTIME_FILE)

    return pd.read_excel(DATA_FILE)


def save_data(df):
    df.to_excel(RUNTIME_FILE, index=False)

def load_gaji():
    return pd.read_excel(GAJI_FILE)


def hitung_nominal(golongan, masa_kerja):
    if pd.isna(golongan) or pd.isna(masa_kerja):
        return 0

    try:
        masa_kerja = int(float(masa_kerja))
    except:
        return 0

    gaji = load_gaji()

    row = gaji[
        (gaji['golongan'] == golongan) &
        (gaji['masa_kerja'] == masa_kerja)
    ]

    if not row.empty:
        return row.iloc[0]['gaji']

    return 0


# 🔥 TAMBAHAN (TIDAK MENGHAPUS APAPUN)
def hitung_tmt_berkala(tmt_input):
    try:
        tmt = datetime.strptime(str(tmt_input), "%Y-%m-%d")
        return tmt.replace(year=tmt.year + 2)
    except:
        return None


# ========================
# LOGIN
# ========================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':

        nip = request.form['nip'].strip()
        password = request.form['password']
        role = request.form['role']

        if role == 'admin' and nip == '15611110' and password == '12345':
            session['user'] = nip
            session['role'] = role
            return redirect(url_for('dashboard'))

        if role == 'pegawai' and password == '12345':

            df = load_data()

            df['nip'] = df['nip'].astype(str)

            pegawai = df[df['nip'] == nip]

            if not pegawai.empty:
                session['user'] = nip
                session['role'] = role
                return redirect(url_for('dashboard'))

    return render_template('login.html')


# ========================
# DASHBOARD
# ========================
@app.route('/')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    df = update_otomatis()
    gaji = load_gaji()

    search = request.args.get('search')
    if search:
        search = str(search)
        df = df[
            df['nama'].astype(str).str.contains(search, case=False, na=False) |
            df['nip'].astype(str).str.contains(search, case=False, na=False) |
            df['golongan'].astype(str).str.contains(search, case=False, na=False)
        ]

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    total_pegawai = len(df)
    total_tabel_gaji = len(gaji)

    today = datetime.today()

    if today.month == 12:
        bulan_depan = 1
        tahun_depan = today.year + 1
    else:
        bulan_depan = today.month + 1
        tahun_depan = today.year

    kgb_bulan_depan = df[
        (df['tmt_berkala'].dt.month == bulan_depan) &
        (df['tmt_berkala'].dt.year == tahun_depan)
    ].copy()

    kgb_bulan_depan['gaji'] = kgb_bulan_depan.apply(
        lambda row: hitung_nominal(row['golongan'], row['masa_kerja']),
        axis=1
    )

    total_kgb_bulan_depan = len(kgb_bulan_depan)
    total_kgb_tahun_ini = len(df[df['tmt_berkala'].dt.year == today.year])

    return render_template(
        'dashboard.html',
        total_pegawai=total_pegawai,
        total_kgb_bulan_depan=total_kgb_bulan_depan,
        total_kgb_tahun_ini=total_kgb_tahun_ini,
        total_tabel_gaji=total_tabel_gaji,
        kgb_list=kgb_bulan_depan.to_dict(orient='records')
    )


# ========================
# LIVE SEARCH (AJAX)
# ========================
@app.route('/search')
def search_pegawai():
    df = load_data()
    keyword = request.args.get('q', '')

    if keyword:
        df = df[df['nama'].astype(str).str.contains(keyword, case=False, na=False)]

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    df['tmt_berkala'] = df['tmt_berkala'].apply(
        lambda x: x.replace(year=x.year + 2) if pd.notnull(x) else x
    )

    df['gaji'] = df.apply(
        lambda row: hitung_nominal(row['golongan'], row['masa_kerja']),
        axis=1
    )

    return {
        "data": df[['nama','nip','golongan','masa_kerja','tmt_berkala','gaji']]
        .to_dict(orient='records')
    }


# ========================
# LAPORAN BERKALA
# ========================
@app.route('/laporan_berkala')
def laporan_berkala():

    df = load_data()

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    df['tmt_berkala'] = df['tmt_berkala'].apply(
        lambda x: x.replace(year=x.year + 2) if pd.notnull(x) else x
    )

    today = datetime.today()
    tahun = today.year
    bulan = today.month

    df = df[
        (df['tmt_berkala'].dt.year == tahun) &
        (df['tmt_berkala'].dt.month <= bulan)
    ]

    df['gaji'] = df.apply(
        lambda row: hitung_nominal(row['golongan'], row['masa_kerja']),
        axis=1
    )

    df['tmt_berkala'] = df['tmt_berkala'].apply(
        lambda x: x.strftime('%d-%m-%Y') if pd.notnull(x) else '-'
    )

    return render_template(
        'berkala.html',
        data=df.to_dict(orient='records')
    )


# ========================
# TAMBAH PEGAWAI
# ========================
@app.route('/tambah', methods=['GET', 'POST'])
def tambah():

    if request.method == 'POST':

        df = load_data()

        tmt_input = request.form['tmt_berkala']

        new = {
            'nama': request.form['nama'],
            'nip': request.form['nip'],
            'golongan': request.form['golongan'],
            'masa_kerja': request.form['masa_kerja'],
            'tmt_berkala': hitung_tmt_berkala(tmt_input)
        }

        df = pd.concat([df, pd.DataFrame([new])], ignore_index=True)

        save_data(df)

        return redirect(url_for('berkala'))

    return render_template('tambah.html')


# ========================
# EDIT PEGAWAI
# ========================
@app.route('/edit/<int:index>', methods=['GET', 'POST'])
def edit(index):

    df = load_data()

    if request.method == 'POST':

        tmt_input = request.form['tmt_berkala']

        df.loc[index] = [
            request.form['nama'],
            request.form['nip'],
            request.form['golongan'],
            request.form['masa_kerja'],
            hitung_tmt_berkala(tmt_input)
        ]

        save_data(df)

        return redirect(url_for('berkala'))

    return render_template(
        'edit.html',
        pegawai=df.iloc[index],
        index=index
    )


# ========================
# HAPUS PEGAWAI
# ========================
@app.route('/hapus/<int:index>')
def hapus(index):

    df = load_data()

    df = df.drop(index)

    df = df.reset_index(drop=True)

    save_data(df)

    return redirect(url_for('berkala'))


# ========================
# DAFTAR BERKALA
# ========================
@app.route('/berkala')
def berkala():

    df = load_data()

    search = request.args.get('search')

    if search:
        df = df[
            df['nama'].astype(str).str.contains(search, case=False, na=False) |
            df['nip'].astype(str).str.contains(search, case=False, na=False) |
            df['golongan'].astype(str).str.contains(search, case=False, na=False)
        ]

    hasil = []

    for i,row in df.iterrows():

        hasil.append({
            'index':i,
            'nama':row['nama'],
            'masa_kerja':row['masa_kerja'],
            'golongan':row['golongan'],
            'gaji':hitung_nominal(row['golongan'],row['masa_kerja'])
        })

    return render_template('berkala.html',data=hasil)


@app.route('/cetak_sk/<int:index>')
def cetak_sk(index):

    df = load_data()

    # jika kolom status_sk belum ada
    if 'status_sk' not in df.columns:
        df['status_sk'] = 'Belum'

    pegawai = df.iloc[index]

    nominal = hitung_nominal(
        pegawai['golongan'],
        pegawai['masa_kerja']
    )

    # ubah status menjadi sudah cetak
    df.loc[index, 'status_sk'] = 'Sudah'

    save_data(df)

    return render_template(
        'sk.html',
        p=pegawai,
        nominal=nominal
    )

# ========================
# CEK TABEL GAJI
# ========================
@app.route('/cek_gaji')
def cek_gaji():
    gaji = load_gaji()
    return render_template('cek_gaji.html', data=gaji.to_dict(orient='records'))


# ========================
# LOGOUT
# ========================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ========================
# AUTO UPDATE DATA (GLOBAL)
# ========================
def update_otomatis():
    df = load_data()

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    df['tmt_berkala'] = df['tmt_berkala'].apply(
        lambda x: x.replace(year=x.year + 2) if pd.notnull(x) else x
    )

    # 🔥 TAMBAHAN MASA KERJA +2
    df['masa_kerja'] = df['masa_kerja'].apply(
        lambda x: int(float(x)) + 2 if pd.notnull(x) else x
    )

    df['gaji'] = df.apply(
        lambda row: hitung_nominal(row['golongan'], row['masa_kerja']),
        axis=1
    )

    return df


# ========================
# LAPORAN SEMUA DATA
# ========================
@app.route('/laporan')
def laporan():

    df = load_data()

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    df['tmt_berkala'] = df['tmt_berkala'].apply(
        lambda x: x.strftime('%d-%m-%Y') if pd.notnull(x) else '-'
    )

    file_path = 'data/laporan_kgb.xlsx'

    df.to_excel(file_path, index=False)

    return f"Laporan berhasil dibuat: {file_path}"


# ========================
# MONITORING KGB TAHUN BERJALAN
# ========================
@app.route('/monitoring_kgb')
def monitoring_kgb():

    df = load_data()

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    bulan_nama = [
        "Januari","Februari","Maret","April","Mei","Juni",
        "Juli","Agustus","September","Oktober","November","Desember"
    ]

    tahun_sekarang = datetime.today().year
    tahun_lama = tahun_sekarang - 2

    data = []

    for i, bulan in enumerate(bulan_nama, start=1):

        # cek data tahun sekarang
        jumlah_sekarang = len(df[
            (df['tmt_berkala'].dt.month == i) &
            (df['tmt_berkala'].dt.year == tahun_sekarang)
        ])

        # jika belum ada ambil dari tahun lama
        if jumlah_sekarang == 0:

            jumlah = len(df[
                (df['tmt_berkala'].dt.month == i) &
                (df['tmt_berkala'].dt.year == tahun_lama)
            ])

        else:
            jumlah = jumlah_sekarang

        data.append({
            "bulan": bulan,
            "nomor": i,
            "jumlah": jumlah
        })

    return render_template(
        "monitoring_kgb.html",
        data=data,
        tahun=tahun_sekarang
    )

@app.route('/monitoring_kgb/<int:bulan>')
def monitoring_detail(bulan):

    df = load_data()

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    tahun_sekarang = datetime.today().year
    tahun_lama = tahun_sekarang - 2

    # ambil data bulan dari tahun sekarang
    df_bulan = df[
        (df['tmt_berkala'].dt.month == bulan) &
        (df['tmt_berkala'].dt.year == tahun_sekarang)
    ]

    # jika kosong ambil dari 2 tahun sebelumnya
    if df_bulan.empty:

        df_bulan = df[
            (df['tmt_berkala'].dt.month == bulan) &
            (df['tmt_berkala'].dt.year == tahun_lama)
        ]

        # ubah tampilannya menjadi tahun sekarang
        df_bulan = df_bulan.copy()
        df_bulan['tmt_berkala'] = df_bulan['tmt_berkala'] + pd.DateOffset(years=2)

        # status otomatis belum cetak
        df_bulan['status'] = "Belum Cetak"

    else:

        df_bulan = df_bulan.copy()
        df_bulan['status'] = "Sudah Cetak"

    bulan_nama = [
        "Januari","Februari","Maret","April","Mei","Juni",
        "Juli","Agustus","September","Oktober","November","Desember"
    ]

    return render_template(
        "monitoring_detail.html",
        data=df_bulan.to_dict(orient='records'),
        bulan=bulan_nama[bulan-1],
        tahun=tahun_sekarang
    )

# ========================
# LAPORAN KGB BULAN DEPAN
# ========================
@app.route('/laporan_bulanan')
def laporan_bulanan():

    df = load_data()

    df['tmt_berkala'] = pd.to_datetime(df['tmt_berkala'], errors='coerce')

    today = datetime.today()

    if today.month == 12:
        bulan = 1
        tahun = today.year + 1
    else:
        bulan = today.month + 1
        tahun = today.year

    df_filter = df[
        (df['tmt_berkala'].dt.month == bulan) &
        (df['tmt_berkala'].dt.year == tahun)
    ]

    file_path = 'data/laporan_bulanan.xlsx'

    df_filter.to_excel(file_path, index=False)

    return f"Laporan bulan depan berhasil dibuat: {file_path}"


# ========================
# RUN
# ========================
if __name__ == '__main__':
    app.run(host="0.0.0.0", port=10000)