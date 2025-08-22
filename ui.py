import streamlit as st
import json
from datetime import date, timedelta

# Importamos nuestro cliente de BNC
from bnc_client.client import BNCClient, BNCAPIError

# --- Configuración de la Página ---
st.set_page_config(page_title="BNC API Test Dashboard", layout="wide")
st.title("🧪 BNC API Test Dashboard")
st.markdown("Una interfaz para probar la integración con la API del Banco Nacional de Crédito.")

# --- Inicialización del Cliente ---
@st.cache_resource
def get_bnc_client():
    try:
        return BNCClient()
    except ValueError as e:
        st.error(f"Error de configuración: {e}. Revisa tu archivo .env")
        return None

client = get_bnc_client()

if not client:
    st.stop()

# --- Funciones Auxiliares de la UI ---
def show_response(response_data):
    """Función para mostrar una respuesta exitosa de la API."""
    st.success("¡Operación exitosa!")
    st.subheader("Respuesta de la API (descifrada):")
    st.json(response_data)

def handle_api_error(e: BNCAPIError):
    """Función para mostrar un error de API de forma detallada."""
    st.error(f"Error de API: {e}")
    if e.raw_response_text:
        st.subheader("Respuesta Cruda del Servidor:")
        # Intentamos formatear como JSON, si falla, lo mostramos como texto plano.
        try:
            parsed_json = json.loads(e.raw_response_text)
            st.json(parsed_json)
        except json.JSONDecodeError:
            st.code(e.raw_response_text, language='text')

# --- Barra Lateral de Navegación ---
st.sidebar.header("Seleccionar Endpoint")
endpoint_options = [
    "Consulta de Saldo Actual",
    "Consulta de Movimientos Recientes",
    "Consulta de Movimientos por Fecha",
    "Validar Transacción por Referencia",
    "Validar Pago Móvil (P2P)",
    "Obtener Lista de Bancos",
    "--- OPERACIONES ---",
    "Emitir Pago Móvil (P2P)",
    "Emitir Cobro (C2P)",
    "Procesar POS Virtual",
]
selected_endpoint = st.sidebar.selectbox("Elige la operación a probar:", endpoint_options)

# --- Área Principal ---

# == SECCIÓN DE CONSULTAS ==

if selected_endpoint == "Consulta de Saldo Actual":
    st.header("Consulta de Saldo Actual")
    if st.button("Consultar Saldo"):
        with st.spinner("Consultando..."):
            try:
                response = client.get_current_balance()
                show_response(response)
            except BNCAPIError as e:
                handle_api_error(e)

elif selected_endpoint == "Consulta de Movimientos Recientes":
    st.header("Consulta de Movimientos Recientes (Últimos 3 días)")
    if st.button("Consultar Movimientos"):
        with st.spinner("Consultando..."):
            try:
                response = client.get_recent_history()
                show_response(response)
            except BNCAPIError as e:
                handle_api_error(e)

elif selected_endpoint == "Consulta de Movimientos por Fecha":
    st.header("Consulta de Movimientos por Rango de Fecha")
    today = date.today()
    one_month_ago = today - timedelta(days=30)
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Fecha de Inicio", one_month_ago)
    with col2:
        end_date = st.date_input("Fecha de Fin", today)

    if st.button("Consultar por Fecha"):
        with st.spinner("Consultando..."):
            try:
                response = client.get_history_by_date(start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
                show_response(response)
            except BNCAPIError as e:
                handle_api_error(e)

elif selected_endpoint == "Validar Transacción por Referencia":
    st.header("Validar Transacción por Referencia")
    with st.form("validate_tx_form"):
        ref = st.number_input("Número de Referencia", value=12350, format="%d")
        submitted = st.form_submit_button("Validar Transacción")
        if submitted:
            with st.spinner("Validando..."):
                try:
                    response = client.validate_transaction(ref)
                    show_response(response)
                except BNCAPIError as e:
                    handle_api_error(e)

elif selected_endpoint == "Validar Pago Móvil (P2P)":
    st.header("Validar Pago Móvil (P2P)")
    with st.form("p2p_validation_form"):
        phone_number = st.text_input("Teléfono del Emisor (Ej: 584242207524)", "584242207524")
        bank_code = st.number_input("Código del Banco Emisor (Ej: 191)", value=191, format="%d")
        amount = st.number_input("Monto (Ej: 10.01)", value=10.01, format="%.2f")
        reference = st.number_input("Número de Referencia (Ej: 12307)", value=12307, format="%d")
        submitted = st.form_submit_button("Validar Pago")
        if submitted:
            with st.spinner("Validando..."):
                try:
                    response = client.validate_p2p_payment(phone_number, bank_code, amount, reference)
                    show_response(response)
                except BNCAPIError as e:
                    handle_api_error(e)

elif selected_endpoint == "Obtener Lista de Bancos":
    st.header("Obtener Lista de Bancos")
    if st.button("Obtener Lista"):
        with st.spinner("Consultando..."):
            try:
                response = client.get_bank_list()
                st.success("¡Operación exitosa!")
                st.subheader("Lista de Bancos:")
                st.dataframe(response, use_container_width=True)
            except BNCAPIError as e:
                handle_api_error(e)

# == SECCIÓN DE OPERACIONES ==

elif selected_endpoint == "--- OPERACIONES ---":
    st.info("Selecciona una operación de la lista.")

elif selected_endpoint == "Emitir Pago Móvil (P2P)":
    st.header("Emitir un Pago Móvil (P2P)")
    st.info("Esta operación enviará un Pago Móvil desde la cuenta de la empresa.")
    with st.form("send_p2p_form"):
        b_phone = st.text_input("Teléfono del Beneficiario", "584242207524")
        b_id = st.text_input("Cédula/RIF del Beneficiario", "V23000760")
        b_name = st.text_input("Nombre del Beneficiario", "Prueba BNC Leo")
        b_amount = st.number_input("Monto a Enviar", value=10.01, format="%.2f")
        b_desc = st.text_input("Descripción", "Prueba Emision P2P")
        submitted = st.form_submit_button("Enviar Pago Móvil")
        if submitted:
            with st.spinner("Enviando..."):
                try:
                    response = client.send_p2p_payment(b_amount, b_id, b_name, b_phone, b_desc)
                    show_response(response)
                except BNCAPIError as e:
                    handle_api_error(e)

elif selected_endpoint == "Emitir Cobro (C2P)":
    st.header("Emitir una Solicitud de Cobro (C2P)")
    st.warning("El Token C2P es de un solo uso. El cliente debe proporcionarlo justo antes de la operación.")
    with st.form("c2p_request_form"):
        d_phone = st.text_input("Teléfono del Cliente a Cobrar", "584242207524")
        d_id = st.text_input("Cédula/RIF del Cliente", "V23000760")
        d_amount = st.number_input("Monto a Cobrar", value=101.0, format="%.2f")
        d_token = st.text_input("Token C2P", "9982783")
        d_terminal = st.text_input("Terminal", "15015840")
        submitted = st.form_submit_button("Enviar Solicitud de Cobro")
        if submitted:
            with st.spinner("Enviando..."):
                try:
                    response = client.send_c2p_request(d_amount, d_id, d_phone, d_token, d_terminal)
                    show_response(response)
                except BNCAPIError as e:
                    handle_api_error(e)

elif selected_endpoint == "Procesar POS Virtual":
    st.header("Procesar Transacción de POS Virtual")
    st.info("Procesa un pago con tarjeta de débito/crédito.")
    with st.form("pos_form"):
        c_amount = st.number_input("Monto", value=32.95, format="%.2f")
        c_number = st.text_input("Número de Tarjeta", "6276093058088765")
        c_exp = st.text_input("Fecha Expiración (MMYYYY)", "122024")
        c_name = st.text_input("Nombre del Tarjetahabiente", "Julian Esteves")
        c_id = st.number_input("Cédula del Tarjetahabiente", value=23000760, format="%d")
        c_cvv = st.number_input("CVV", value=467, format="%d")
        c_pin = st.number_input("PIN", value=1234, format="%d")
        c_affil = st.number_input("Número de Afiliación", value=860112192, format="%d")

        submitted = st.form_submit_button("Procesar Pago con Tarjeta")
        if submitted:
            with st.spinner("Procesando..."):
                try:
                    response = client.send_pos_virtual_transaction(
                        amount=c_amount, card_number=c_number, expiration_date=c_exp,
                        cardholder_name=c_name, account_type=20, cvv=c_cvv,
                        card_pin=c_pin, cardholder_id=c_id, affiliation_number=c_affil
                    )
                    show_response(response)
                except BNCAPIError as e:
                    handle_api_error(e)