import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from datetime import date

# 1. Configuration de la page
st.set_page_config(page_title="Les Brocs de Charlotte", layout="wide")

# 2. Connexion Base de Données
conn = sqlite3.connect('compta_meubles.db')
c = conn.cursor()

# Création des tables
c.execute(
    'CREATE TABLE IF NOT EXISTS inventaire (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT, categorie TEXT, description TEXT, dimensions TEXT, cout_achat REAL, cout_materiaux REAL, heures_mo REAL, tarif_horaire REAL, cout_total REAL, statut TEXT, date_entree TEXT)')
c.execute(
    'CREATE TABLE IF NOT EXISTS ventes (id_vente INTEGER PRIMARY KEY AUTOINCREMENT, id_meuble INTEGER, nom_meuble TEXT, prix_vente_final REAL, date_vente TEXT, id_client INTEGER, plateforme TEXT, mode_paiement TEXT, taux_ursaf REAL, marge_nette REAL)')
c.execute(
    'CREATE TABLE IF NOT EXISTS depenses (id_depense INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, categorie TEXT, montant_ttc REAL, methode_paiement TEXT)')
c.execute('CREATE TABLE IF NOT EXISTS clients (id_client INTEGER PRIMARY KEY AUTOINCREMENT, nom_client TEXT)')
conn.commit()

st.title("🪑 Les Brocs de Charlotte - Gestion")

# --- DÉFINITION DES ONGLETS (C'est ici que tab_ventes est créé) ---
tab_stats, tab_stock, tab_ventes, tab_depenses, tab_clients = st.tabs([
    "📊 Dashboard Finances",
    "📦 Gestion du Stock",
    "💰 Registre des Ventes",
    "💸 Dépenses",
    "👥 Base Clients"
])

# --- 1. DASHBOARD FINANCES ---
with tab_stats:
    st.header("Analyse de l'activité")
    df_v = pd.read_sql_query("SELECT * FROM ventes", conn)
    df_d = pd.read_sql_query("SELECT * FROM depenses", conn)

    if not df_v.empty:
        df_v['date_vente'] = pd.to_datetime(df_v['date_vente'])
        df_v['Mois'] = df_v['date_vente'].dt.strftime('%Y-%m')

        ca_total = df_v['prix_vente_final'].sum()
        marge_t = df_v['marge_nette'].sum()
        depenses_t = df_d['montant_ttc'].sum() if not df_d.empty else 0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Chiffre d'Affaires", f"{ca_total:,.2f} €")
        c2.metric("Marge Nette Ventes", f"{marge_t:,.2f} €")
        c3.metric("Dépenses Net", f"{depenses_t:,.2f} €")
        c4.metric("Bénéfice Net", f"{(marge_t - depenses_t):.2f} €")

        st.divider()
        col_g1, col_g2 = st.columns(2)
        with col_g1:
            fig_ca = px.bar(df_v.groupby('Mois')['prix_vente_final'].sum().reset_index(), x='Mois',
                            y='prix_vente_final', title="CA par mois", color_discrete_sequence=['#d4a373'])
            st.plotly_chart(fig_ca, use_container_width=True)
        with col_g2:
            fig_marge = px.bar(df_v.groupby('Mois')['marge_nette'].sum().reset_index(), x='Mois', y='marge_nette',
                               title="Marge par mois", color_discrete_sequence=['#27AE60'])
            st.plotly_chart(fig_marge, use_container_width=True)
    else:
        st.info("Bienvenue ! Ajoutez vos premières ventes pour voir les graphiques.")

# --- 2. GESTION DU STOCK ---
with tab_stock:
    st.header("📦 Stock actuel")
    with st.expander("➕ Ajouter un nouveau meuble"):
        with st.form("add_meuble"):
            c1, c2 = st.columns(2)
            with c1:
                nom = st.text_input("Nom du meuble")
                cat = st.selectbox("Catégorie", ["Commode", "Table", "Assise", "Armoire", "Autre"])
                dims = st.text_input("Dimensions")
            with c2:
                c_achat = st.number_input("Prix d'achat (€)", min_value=0.0)
                h_mo = st.number_input("Heures de travail", min_value=0.0)
                t_horaire = st.number_input("Tarif horaire (€)", value=25.0)
            if st.form_submit_button("Ajouter au stock"):
                c_total = c_achat + (h_mo * t_horaire)
                c.execute("INSERT INTO inventaire (nom, categorie, statut, cout_total, date_entree) VALUES (?,?,?,?,?)",
                          (nom, cat, "En stock", c_total, str(date.today())))
                conn.commit()
                st.success(f"{nom} ajouté !")
                st.rerun()

    df_s = pd.read_sql_query("SELECT * FROM inventaire WHERE statut != 'Vendu'", conn)
    st.dataframe(df_s, use_container_width=True)

# --- 3. REGISTRE DES VENTES ---
with tab_ventes:
    st.header("💰 Enregistrer une vente")
    meubles_dispo = pd.read_sql_query("SELECT id, nom, cout_total FROM inventaire WHERE statut != 'Vendu'", conn)
    clients_dispo = pd.read_sql_query("SELECT id_client, nom_client FROM clients", conn)

    if not meubles_dispo.empty and not clients_dispo.empty:
        with st.form("vendre"):
            c1, c2 = st.columns(2)
            with c1:
                choix_m = st.selectbox("Sélectionner le meuble", meubles_dispo['nom'].tolist())
                choix_c = st.selectbox("Sélectionner l'acheteur", clients_dispo['nom_client'].tolist())
                p_vente = st.number_input("Prix de vente final (€)", min_value=0.0)
            with c2:
                plat = st.selectbox("Plateforme", ["Leboncoin", "Instagram", "Boutique", "Autre"])
                ursaf = st.number_input("URSSAF (%)", value=12.3)
                d_v = st.date_input("Date de la vente", date.today())

            if st.form_submit_button("Confirmer la vente"):
                id_m = int(meubles_dispo[meubles_dispo['nom'] == choix_m]['id'].values[0])
                c_total_meuble = meubles_dispo[meubles_dispo['nom'] == choix_m]['cout_total'].values[0]
                id_c = int(clients_dispo[clients_dispo['nom_client'] == choix_c]['id_client'].values[0])
                m_net = p_vente - c_total_meuble - (p_vente * (ursaf / 100))

                c.execute(
                    "INSERT INTO ventes (id_meuble, nom_meuble, prix_vente_final, date_vente, id_client, plateforme, taux_ursaf, marge_nette) VALUES (?,?,?,?,?,?,?,?)",
                    (id_m, choix_m, p_vente, str(d_v), id_c, plat, ursaf, m_net))
                c.execute("UPDATE inventaire SET statut='Vendu' WHERE id=?", (id_m,))
                conn.commit()
                st.success("Vente enregistrée !")
                st.rerun()

    elif clients_dispo.empty:
        st.warning("⚠️ Créez d'abord un client dans l'onglet 'Base Clients'.")

    st.divider()
    st.subheader("Historique des ventes")
    df_v_histo = pd.read_sql_query("SELECT * FROM ventes", conn)
    st.dataframe(df_v_histo, use_container_width=True)

# --- 4. DEPENSES ---
with tab_depenses:
    st.header("💸 Dépenses")
    with st.form("add_dep"):
        c1, c2 = st.columns(2)
        with c1:
            m_ttc = st.number_input("Montant TTC (€)", min_value=0.0)
            cat_d = st.text_input("Catégorie (Loyer, Outils...)")
        with c2:
            meth = st.selectbox("Paiement", ["CB", "Espèces", "Virement"])
            d_d = st.date_input("Date", date.today())
        if st.form_submit_button("Enregistrer"):
            c.execute("INSERT INTO depenses (date, categorie, montant_ttc, methode_paiement) VALUES (?,?,?,?)",
                      (str(d_d), cat_d, m_ttc, meth))
            conn.commit()
            st.success("Dépense enregistrée")
            st.rerun()
    st.dataframe(pd.read_sql_query("SELECT * FROM depenses", conn), use_container_width=True)

# --- 5. CLIENTS ---
with tab_clients:
    st.header("👥 Base Clients")
    with st.form("add_c"):
        n_c = st.text_input("Nom complet du client")
        if st.form_submit_button("Créer client"):
            c.execute("INSERT INTO clients (nom_client) VALUES (?)", (n_c,))
            conn.commit()
            st.success("Client créé !")
            st.rerun()
    st.dataframe(pd.read_sql_query("SELECT * FROM clients", conn), use_container_width=True)