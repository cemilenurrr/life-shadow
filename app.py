import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from sklearn.linear_model import LinearRegression
import yfinance as yf
from datetime import datetime, timedelta

# Page config
st.set_page_config(page_title="Life Shadow", layout="wide", page_icon="📈")

st.title("Life Shadow")
st.markdown("Günlük *keyfi* harcamalarınızın Alternatif Maliyetini ve Davranışsal Finans etkilerini görün.")

# Sidebar for Setup & Input
with st.sidebar:
    st.header("1. Parametreler")
    inflation_rate = st.slider("Beklenen Enflasyon Oranı (i%)", min_value=0.0, max_value=120.0, value=45.0, step=1.0) / 100
    years = st.slider("Projeksiyon Süresi (Yıl)", min_value=1, max_value=30, value=10, step=1)
    
    st.header("2. Referans Varlık Karşılaştırması")
    asset_choice = st.selectbox("Referans Varlık", ["SPY (S&P 500)", "GLD (Altın)", "BTC-USD (Bitcoin)", "Özel Giriş"])
    if asset_choice == "Özel Giriş":
        ticker_symbol = st.text_input("Göreceli Hisse/Endeks Sembolü", value="QQQ")
    else:
        ticker_symbol = asset_choice.split()[0]
        
    st.header("3. Tasarruf Hedefi Modülü")
    savings_target_pct = st.slider("Verimsiz (Mutluluk<5) Harcamaları Azaltma Hedefi (%)", min_value=0, max_value=100, value=20, step=5)
    
    st.header("4. Ömür Değeri Tanımı (Zaman)")
    monthly_income = st.number_input("Aylık Net Gelir (TL)", min_value=1.0, value=45000.0, step=5000.0)
    monthly_hours = st.number_input("Aylık Mesai + Yol Süresi (Saat)", min_value=1, value=200, step=10)
    hourly_wage = monthly_income / monthly_hours if monthly_hours > 0 else 1
    st.info(f"1 Saatlik Emeğinizin Değeri: **₺{hourly_wage:,.2f}**")
    
    st.header("5. Hedef-Ömür Bağlantısı")
    target_name = st.text_input("Hedefiniz (Örn: Tatil, Bilgisayar)", value="Yurt Dışı Tatili")
    target_amount = st.number_input("Hedef Tutarı (TL)", min_value=1.0, value=50000.0, step=5000.0)
    target_hours = target_amount / hourly_wage
    st.markdown(f"*(Bu hedefe ulaşmak için toplam **{target_hours:.0f} saat** çalışmanız gerekiyor.)*")
    
    # Fetch historical data to estimate return
    try:
        ticker_data = yf.Ticker(ticker_symbol)
        ticker_hist = ticker_data.history(period="5y")
        if not ticker_hist.empty:
            start_price = ticker_hist['Close'].iloc[0]
            end_price = ticker_hist['Close'].iloc[-1]
            diff_years = max((ticker_hist.index[-1] - ticker_hist.index[0]).days / 365.25, 1)
            annual_return_est = (end_price / start_price) ** (1/diff_years) - 1
            st.success(f"**{ticker_symbol}** Son 5 Yıllık Yıllıklandırılmış Getiri: %{annual_return_est*100:.2f}")
        else:
            annual_return_est = 0.12 # Fallback
            st.warning("Veri alınamadı, varsayılan getiri kullanılıyor.")
    except Exception as e:
        annual_return_est = 0.12 # Fallback
        st.warning(f"Veri çekme hatası. Varsayılan getiri kullanılıyor. Hata: {e}")
        
    market_return = st.number_input("Beklenen Yıllık Nominal Getiri (r%)", value=float(annual_return_est*100), step=1.0) / 100

# 3. Data Entry
st.header("Harcama Veri Girişi (Keyfi Tüketim)")

col1, col2 = st.columns([1, 2])

# Demo data generation
def create_demo_data():
    np.random.seed(42)
    categories = ['Dışarıda Yemek', 'Abonelik', 'Giyim', 'Teknoloji', 'Eğlence']
    data = []
    for i in range(40):
        cat = np.random.choice(categories)
        cost = np.random.uniform(300, 4000)
        hap = np.random.normal(7, 2) - (cost / 1500) # Diminishing marginal utility simulation
        hap = max(1, min(10, hap))
        data.append({'Tarih': pd.to_datetime('today') - pd.Timedelta(days=np.random.randint(1, 90)),
                     'Kategori': cat, 'Tutar (TL)': round(cost, 2), 'Mutluluk Puanı (1-10)': round(hap, 1)})
    df = pd.DataFrame(data).sort_values('Tarih').reset_index(drop=True)
    df['Tarih'] = df['Tarih'].dt.date
    return df

if 'df' not in st.session_state:
    st.session_state.df = create_demo_data()

# Mathematical Core moves up so we can use it for standard display
model_rate = market_return - inflation_rate

with col1:
    with st.form("add_expense"):
        expense_date = st.date_input("Tarih", value='today')
        cat = st.selectbox("Kategori", ['Dışarıda Yemek', 'Abonelik', 'Giyim', 'Teknoloji', 'Eğlence', 'Diğer'])
        amount = st.number_input("Tutar (TL)", min_value=1.0, value=500.0)
        happiness = st.slider("Bu harcamadan alınan Mutluluk Puanı", 1.0, 10.0, 5.0, step=0.5)
        submitted = st.form_submit_button("Harcama Ekle")
        if submitted:
            new_row = pd.DataFrame([{'Tarih': expense_date, 'Kategori': cat, 'Tutar (TL)': amount, 'Mutluluk Puanı (1-10)': happiness}])
            st.session_state.df = pd.concat([st.session_state.df, new_row], ignore_index=True)
            hours_spent = amount / hourly_wage
            days_spent = hours_spent / 8
            st.success("Harcama Life Shadow'a eklendi.")
            st.warning(f"⏳ **Zaman Etiketi:** Bu ürüne (₺{amount:,.2f}) sahip olmak için tam **{hours_spent:.1f} saat** (yaklaşık {days_spent:.1f} iş günü) boyunca çalıştınız.")
            st.error(f"🎯 **Hedef Kontrolü:** Bu harcamayı yapmak, '{target_name}' hedefinizi **{hours_spent:.1f} saat** daha ileriye ertelemek demektir. Bu harcama, hayalinizden daha mı değerli?")

df = st.session_state.df.copy()
df['Vazgeçilen FV'] = df['Tutar (TL)'] * ((1 + model_rate) ** years)
df['Emek Maliyeti (Saat)'] = (df['Tutar (TL)'] / hourly_wage).round(1)
df['Gelecekteki Emek Değeri (Saat)'] = (df['Vazgeçilen FV'] / hourly_wage).round(1)
# New Metric: Happiness per Time (HpT)
df['Zaman Başına Mutluluk (HpT)'] = (df['Mutluluk Puanı (1-10)'] / df['Emek Maliyeti (Saat)'].mask(df['Emek Maliyeti (Saat)'] == 0, 0.1)).round(2)

with col2:
    st.dataframe(df[['Tarih', 'Kategori', 'Tutar (TL)', 'Mutluluk Puanı (1-10)', 'Emek Maliyeti (Saat)', 'Zaman Başına Mutluluk (HpT)', 'Gelecekteki Emek Değeri (Saat)']], use_container_width=True, height=250)

total_spent = df['Tutar (TL)'].sum()
fv_portfolio = df['Vazgeçilen FV'].sum()
fv_nominal = total_spent * ((1 + market_return) ** years)

st.divider()

st.header("📊 Ekonomik Analiz: Alternatif Maliyet (Opportunity Cost)")
st.latex(r"FV = PV \times (1 + r - i)^n")

metrics_col1, metrics_col2, metrics_col3 = st.columns(3)
metrics_col1.metric("Toplam Keyfi Harcama (PV)", f"₺{total_spent:,.2f}")
metrics_col2.metric(f"{years} Yıl Sonraki Nominal Değeri", f"₺{fv_nominal:,.2f}")

is_positive = fv_portfolio > total_spent
metrics_col3.metric(f"Reel Gelecek Değer (FV)", f"₺{fv_portfolio:,.2f}", 
                    delta=f"{fv_portfolio - total_spent:,.2f} ₺ (Reel Getiri)" if is_positive else f"{fv_portfolio - total_spent:,.2f} ₺ (Satınalma Gücü Kaybı)", 
                    delta_color="normal" if is_positive else "inverse")

if not is_positive:
    st.error(f"**📉 Negatif Reel Getiri Tespiti:**\n\nReel Gelecek Değerin (₺{fv_portfolio:,.2f}), Toplam Harcamadan (₺{total_spent:,.2f}) daha düşük görünmesinin sebebi, Beklenen Enflasyon Oranının (%{inflation_rate*100:.0f}), seçilen varlığın getirisinden ({ticker_symbol}: %{market_return*100:.2f}) daha **yüksek** olmasıdır.\n\nBu durum, paranızı yatırımda tutmanın bile enflasyon karşısında reel satın alma gücünüzü eriteceği anlamına gelir. Bu da paranın zaman değeri ve **Negatif Reel Getiri** kavramını hissetmek için çarpıcı bir örnektir. Enflasyonu yenen bir referans varlık seçmeyi deneyin.")

st.divider()

col_charts1, col_charts2 = st.columns(2)

with col_charts1:
    # 1. Regression: Spending rate vs Potential Growth
    st.subheader("📈 Harcama İvmesi vs. Portföy Büyümesi Korelasyonu")
    st.markdown("Scikit-learn OLS Modeli ile harcama hızının gelecekteki alternatif maliyete etkisi:")
    
    df_sorted = df.sort_values('Tarih').copy()
    df_sorted['Kümülatif Harcama'] = df_sorted['Tutar (TL)'].cumsum()
    
    # Calculate Opportunity Cost for Cumulative Spending
    df_sorted['Potansiyel Gelecek Değer'] = df_sorted['Kümülatif Harcama'] * ((1 + model_rate) ** years)
    df_sorted['Sıra'] = range(1, len(df_sorted) + 1) # independent variable (velocity placeholder)
    
    # OLS Regression
    X = df_sorted[['Kümülatif Harcama']]
    y = df_sorted['Potansiyel Gelecek Değer']
    model = LinearRegression()
    model.fit(X, y)
    y_pred = model.predict(X)
    
    r_sq = model.score(X, y)
    
    fig_reg = px.scatter(df_sorted, x='Kümülatif Harcama', y='Potansiyel Gelecek Değer', 
                         hover_data=['Kategori', 'Tarih'],
                         title=f'Regresyon Doğrusu (R² = {r_sq:.2f})',
                         labels={'Kümülatif Harcama': 'Birikimli Tüketim (PV - TL)', 'Potansiyel Gelecek Değer': f'Vazgeçilen Portföy Büyüklüğü (FV - TL)'})
    
    fig_reg.add_trace(go.Scatter(x=df_sorted['Kümülatif Harcama'], y=y_pred, mode='lines', name='OLS Regresyon', line=dict(color='red', dash='dash')))
    fig_reg.update_layout(template="plotly_dark")
    st.plotly_chart(fig_reg, use_container_width=True)

with col_charts2:
    # 2. Cost-Benefit Matrix (Happiness vs Potential Return)
    st.subheader("🎯 Fayda-Maliyet Saçılım Grafiği (Scatter Plot)")
    st.markdown("Sol üst köşe: **Verimsiz Bölge** (Az Mutluluk & Çok Maliyet)")
    
    # Vazgeçilen FV computation moved earlier for table view
    df['Birim Fayda Maliyeti'] = df['Vazgeçilen FV'] / df['Mutluluk Puanı (1-10)']
    
    fig_matrix = px.scatter(df, x='Mutluluk Puanı (1-10)', y='Vazgeçilen FV', color='Kategori', size='Tutar (TL)',
                            hover_data=['Tarih', 'Kategori', 'Birim Fayda Maliyeti'],
                            title='Mutluluk Puanı vs Alternatif Maliyet',
                            labels={'Mutluluk Puanı (1-10)': 'Bildirilen Anlık Fayda (1-10)', 'Vazgeçilen FV': 'Alternatif Maliyet (Vazgeçilen FV)'})
    
    mid_x = 5.0 # Mutluluk eşiği
    mid_y = df['Vazgeçilen FV'].median()
    
    # Highlight the inefficient region (Top-Left quadrant: low happiness, high cost)
    max_y = df['Vazgeçilen FV'].max() * 1.05
    fig_matrix.add_shape(type="rect", x0=0.5, y0=mid_y, x1=5.0, y1=max_y, fillcolor="red", opacity=0.1, line_width=0)
    fig_matrix.add_annotation(x=2.5, y=mid_y + (max_y - mid_y)/2, text="🛑 Verimsiz Bölge", showarrow=False, font=dict(color="red", size=16))
    
    # Add quadrant lines
    fig_matrix.add_vline(x=mid_x, line_dash="dot", line_color="gray", opacity=0.5)
    fig_matrix.add_hline(y=mid_y, line_dash="dot", line_color="gray", opacity=0.5)
    
    fig_matrix.update_layout(template="plotly_dark")
    st.plotly_chart(fig_matrix, use_container_width=True)

st.divider()

st.subheader("🕵️‍♂️ Ömür Hırsızları (Zaman Maliyeti Lider Tablosu)")
col_leader1, col_leader2 = st.columns([1, 1])

# Calculate Time consumption by category
df_time_aggr = df.groupby('Kategori').agg(
    Toplam_Saat=('Emek Maliyeti (Saat)', 'sum'),
    Ort_Mutluluk=('Mutluluk Puanı (1-10)', 'mean')
).reset_index().sort_values(by='Toplam_Saat', ascending=False)

with col_leader1:
    st.markdown("**En Çok Zaman Tüketen Kategoriler**")
    for _, row in df_time_aggr.iterrows():
        cat = row['Kategori']
        saat = row['Toplam_Saat']
        puan = row['Ort_Mutluluk']
        flag = "🚩" if puan < 5 else "✅"
        st.markdown(f"- {flag} **{cat}:** Toplam {saat:.1f} saat çalışma (yaklaşık {saat/8:.1f} iş günü), Mutluluk: {puan:.1f}/10")

with col_leader2:
    st.markdown("**Verimlilik (ROI) Skoru Analizi**")
    if not df_time_aggr.empty:
        en_verimsiz = df_time_aggr.sort_values(by='Ort_Mutluluk').iloc[0]
        st.warning(f"**Analiz Sonucu:** Bu ay **{en_verimsiz['Kategori']}** kategorisine ömrünüzden {en_verimsiz['Toplam_Saat']:.1f} saat verdiniz ancak ortalama mutluluk puanınız sadece {en_verimsiz['Ort_Mutluluk']:.1f}. Bu, sizin için en verimsiz harcama alanıdır.")
        st.info(f"👉 **Dürtme (Nudge):** Eğer en verimsiz kategoriniz olan '{en_verimsiz['Kategori']}' harcamalarınızı %50 azaltırsanız, bugün hem **{en_verimsiz['Toplam_Saat']/2:.1f} saat özgürlük** kazanmış olurdunuz hem de bu tutarı Life Shadow'a eklerdiniz.")

st.divider()

st.subheader("⏱️ Zaman Başına Mutluluk (HpT) Analizi (Bölge Sınıflandırması)")
col_hpt1, col_hpt2, col_hpt3 = st.columns(3)

with col_hpt1:
    st.error("**Kritik Uyarı Bölgesi**\n\n*(Yüksek Zaman / Düşük Mutluluk)*\n\nBu kategorideki harcamalar için ömrünüzden feragat ediyorsunuz ama yeterli tatmin alamıyorsunuz. Burayı kısıp 'Life Shadow'a aktarmak size özgürlük kazandırır.")

with col_hpt2:
    st.success("**Verimli Bölge**\n\n*(Düşük Zaman / Yüksek Mutluluk)*\n\nAz bir çalışma saatiyle büyük keyif alınan harcamalar. Finansal huzurun anahtarı buradadır. (Yüksek HpT)")

with col_hpt3:
    st.warning("**Lüks/Keyif Bölgesi**\n\n*(Yüksek Zaman / Yüksek Mutluluk)*\n\nÇok çalışma gerektirir ama karşılığında yüksek mutluluk verir. Rasyonel bir yaşam kalitesi yatırımı.")

st.divider()

col_pie, col_scenario = st.columns(2)

with col_pie:
    st.subheader("🥧 Kategori Bazlı Kıyaslama")
    st.markdown("Hangi kategori toplam portföyü ne kadar eritiyor?")
    
    fig_pie = px.pie(df, values='Vazgeçilen FV', names='Kategori', title='Life Shadow Kategori Dağılımı (Vazgeçilen Değer üzerinden)',
                     hole=0.4, color_discrete_sequence=px.colors.qualitative.Pastel)
    fig_pie.update_traces(textposition='inside', textinfo='percent+label')
    fig_pie.update_layout(template="plotly_dark")
    st.plotly_chart(fig_pie, use_container_width=True)

with col_scenario:
    st.subheader("🔮 Dinamik Senaryolar & Tasarruf Hedefi")
    
    # Tasarruf Hedefi Modülü
    wasteful_subset = df[df['Mutluluk Puanı (1-10)'] < 5]
    wasteful_total_fv = wasteful_subset['Vazgeçilen FV'].sum()
    saved_fv = wasteful_total_fv * (savings_target_pct / 100)
    
    # Check if there are wasteful spends
    if len(wasteful_subset) > 0:
        st.info(f"👉 **Tasarruf Hedefi:** Eğlence/Keyfi harcamalarınızda (Mutluluk < 5 olanlar) bu ay **%{savings_target_pct}** kesinti yapsaydınız, {years} yıl sonra ekstradan **₺{saved_fv:,.2f}** kazanacaktınız.")
    else:
        st.success("Harika! Mutluluk puanı 5'in altında olan verimsiz harcamanız bulunmuyor.")
    
    # Karşılaştırmalı Referans Varlık Modülü
    st.markdown("**Eğer bu parayı alternatif bir varlığa (SPY, Altın, Bitcoin) koysaydım ne olurdu?**")
    
    # Static estimates for comparison logic (just for dynamic narrative demonstration)
    scenario_returns = {
        f'{ticker_symbol} (Seçili)': market_return,
        'SPY (S&P 500)': 0.11,
        'GLD (Altın)': 0.08,
        'BTC (Bitcoin)': 0.45,
    }
    
    scenarios_fv = []
    for k, v in scenario_returns.items():
        real_v = v - inflation_rate  # Consistency with the rest of the app
        s_fv = total_spent * ((1 + real_v) ** years) if (1 + real_v) > -1.0 else 0
        scenarios_fv.append({'Varlık Tipi': k, 'Reel Değer (TL)': s_fv})
        
    df_scen = pd.DataFrame(scenarios_fv)
    fig_scen = px.bar(df_scen, x='Varlık Tipi', y='Reel Değer (TL)', color='Varlık Tipi', 
                      title=f"Farklı Varlıklarda {years} Yıl Sonraki Reel Büyüklük",
                      text_auto='.2s', color_discrete_sequence=px.colors.qualitative.Set2)
    fig_scen.update_layout(template="plotly_dark", showlegend=False)
    st.plotly_chart(fig_scen, use_container_width=True)

st.divider()

# Nudge Theory Applied
st.header("🧠 Davranışsal Finans: Dürtme (Nudge) Algoritmaları")

# Find the category with lowest Happiness per unit of Potential Return
df_aggr = df.groupby('Kategori').agg(
    Ort_Birim_Maliyet=('Birim Fayda Maliyeti', 'mean'), 
    Toplam_Harcama=('Tutar (TL)', 'sum'),
    Ort_Mutluluk=('Mutluluk Puanı (1-10)', 'mean')
).reset_index()

if not df_aggr.empty:
    worst_cat = df_aggr.sort_values(by='Ort_Birim_Maliyet', ascending=False).iloc[0]
    best_cat = df_aggr.sort_values(by='Ort_Birim_Maliyet', ascending=True).iloc[0]
    wasteful_spending = df[df['Mutluluk Puanı (1-10)'] < 5]
    
    col_nudge1, col_nudge2 = st.columns(2)
    
    with col_nudge1:
        st.info(f"**📉 Marjinal Tasarruf Eğilimi (MPS) Uyarıcısı:**\n\nEn verimsiz harcama kategoriniz **{worst_cat['Kategori']}** olarak analiz edildi. Bu alana harcadığınız her 1 birim mutluluk için, gelecekteki portföyünüzden ortalama **₺{worst_cat['Ort_Birim_Maliyet']:,.2f}** vazgeçiyorsunuz.")
        
    with col_nudge2:
        if not wasteful_spending.empty:
            st.warning(f"**🚨 Savurganlık (Waste) Tespiti:**\n\nMutluluk puanı 5'in altında olan **{len(wasteful_spending)}** adet işlem tespit edildi (Toplam: ₺{wasteful_spending['Tutar (TL)'].sum():,.2f}). Bu tutarı tüketmek yerine MPS'ye dahil etseydiniz, {years} yıl sonra portföyünüze reel **₺{wasteful_spending['Vazgeçilen FV'].sum():,.2f}** katacaktınız.")
        else:
            st.success("Tebrikler, tüm harcamalarınız yüksek mutluluk skoru ile sınıflandırılmış! Tüketim sepetiniz rasyonel görünüyor.")

    st.markdown(f"""
    > 💡 **Life Shadow Tavsiyesi:** Rasyonel Seçim Teorisi kapsamında, sıradaki tüketimlerinizin bir kısmını **{worst_cat['Kategori']}** kategorisinden keserek, onu pasif olarak **{ticker_symbol}** varlığına yönlendirmeniz önerilmektedir. Zira **{best_cat['Kategori']}** harcamalarınız size oransal olarak çok daha fazla rasyonel fayda saplamaktadır.
    """)
    
    # Zaman Portföyü Analizi Nudge
    top_cat = df_aggr.sort_values(by='Toplam_Harcama', ascending=False).iloc[0]
    hours_spent_cat = top_cat['Toplam_Harcama'] / hourly_wage
    hours_saved_next_month = hours_spent_cat * 0.20
    st.info(f"⏳ **Zaman Portföyü Analizi:** Bu ay en çok harcama yaptığınız **'{top_cat['Kategori']}'** kategorisi, ömrünüzün tam **{hours_spent_cat:.1f} saatine** mal oldu. Eğer bu süreyi geri kazanmak isterseniz, bir sonraki ay bu kategorideki harcamalarınızı %20 azaltarak **{hours_saved_next_month:.1f} saatlik özgürlük** kazanabilirsiniz.")

    # Gereksiz Harcamadan Vazgeçme Senaryosu (Hedef)
    wasteful_subset = df[df['Mutluluk Puanı (1-10)'] < 5]
    if len(wasteful_subset) > 0:
        wasteful_total_tl = wasteful_subset['Tutar (TL)'].sum()
        wasteful_total_saat = wasteful_total_tl / hourly_wage
        st.success(f"🎯 **Hedef-Ömür Analizi:** Ayda ortalama **₺{wasteful_total_tl:,.0f}**'yi ({wasteful_total_saat:.1f} saatinizi) 4 puan altı verimsiz kalemlere harcıyorsunuz. Eğer bunlardan vazgeçerseniz, **'{target_name}'** hedefinize çok daha erken ulaşabilir ve fazladan saatlerce mesai yapmaktan kurtulabilirsiniz.")
        
    # Emeklilik Bonus Notu
    if len(df) >= 5:
        worst_5_fv = df.sort_values(by='Mutluluk Puanı (1-10)').head(5)['Vazgeçilen FV'].sum()
        months_of_freedom = worst_5_fv / monthly_income if monthly_income > 0 else 0
        st.markdown(f"**💡 Life Shadow Emeklilik Bonusu:** Eğer en verimsiz **5** harcamanızı yapmayıp **{ticker_symbol}** varlığına yönlendirseydiniz; {years} yıl sonraki reel getiriyle, bugünün şartlarında **{months_of_freedom:.1f} ay** boyunca hiç çalışmadan aynı hayat standardınızı sürdürebilecektiniz.")

    st.divider()
    
    st.subheader("✉️ Gelecekteki Senden Bir Mektup Var")
    
    last_expense = df.sort_values(by='Tarih').iloc[-1]
    last_is_wasteful = last_expense['Mutluluk Puanı (1-10)'] < 5
    
    wasteful_total_tl = wasteful_spending['Tutar (TL)'].sum() if not wasteful_spending.empty else 0
    wasteful_total_saat = wasteful_total_tl / hourly_wage
    remaining_target_hours = target_hours - wasteful_total_saat
    
    if last_is_wasteful and last_expense['Tutar (TL)'] > (monthly_income * 0.05):
        # 2. Life Shadow Hatırlatıcısı (Son harcama verimsiz ve pahalıysa)
        saat = last_expense['Emek Maliyeti (Saat)']
        fv_val = last_expense['Vazgeçilen FV']
        st.error(f"**Gelecekteki Sen:** Bir saniye... Az önce onayladığın bu '{last_expense['Kategori']}' harcaması için ömrünün **{saat:.1f} saatini** verdin. Eğer bu parayı benim için ({ticker_symbol}) ayırsaydın, 10 yıl sonra bu para reel olarak **₺{fv_val:,.0f}** olacaktı. Bu harcama, benim gelecekteki huzurumdan daha mı değerli?")
        
    elif 0 < remaining_target_hours <= 40:
        # 3. Hedefe Yaklaşma Kutlaması (Kalan 40 saat veya daha azsa)
        st.info(f"**Gelecekteki Sen:** Bak, '{target_name}' hedefine sadece **{remaining_target_hours:.0f} saatlik** 'verimsiz harcama' mesafesi kaldı. Sabret, onu almak için fazladan mesai yapmana gerek kalmayacak; sadece bugünkü 'gereksiz' alışverişlerden vazgeçmen yeterli! 🎯")
        
    else:
        # 1. Zaman Özgürlüğü Tebriği
        saved_weeks = saved_fv / (monthly_income / 4) if monthly_income > 0 else 0
        st.success(f"**Gelecekteki Sen:** Harika gidiyorsun! Bugünkü disiplinin sayesinde {years} yıl sonraki bana tam **{saved_weeks:.1f} hafta** hiç çalışmadan tatil yapma özgürlüğü hediye ettin. Şimdiden teşekkürler! 🏖️")
