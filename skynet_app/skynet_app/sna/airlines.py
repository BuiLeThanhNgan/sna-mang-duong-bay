"""Tra cứu tên hãng bay từ mã ICAO 3 ký tự (tiền tố callsign).

Chỉ liệt kê các hãng xuất hiện nhiều trong dữ liệu; mã không có trong
bảng sẽ được hiển thị nguyên dạng.
"""

AIRLINES = {
    "DAL": "Delta Air Lines", "UAL": "United Airlines", "SWA": "Southwest Airlines",
    "AAL": "American Airlines", "SKW": "SkyWest Airlines", "RYR": "Ryanair",
    "DLH": "Lufthansa", "RPA": "Republic Airways", "ASA": "Alaska Airlines",
    "ENY": "Envoy Air", "AFR": "Air France", "EDV": "Endeavor Air", "KLM": "KLM",
    "JBU": "JetBlue", "EJA": "NetJets", "FFT": "Frontier Airlines",
    "THY": "Turkish Airlines", "SAS": "Scandinavian Airlines", "EZY": "easyJet",
    "ACA": "Air Canada", "JIA": "PSA Airlines", "BAW": "British Airways",
    "IGO": "IndiGo", "ANA": "All Nippon Airways", "SWR": "Swiss",
    "WJA": "WestJet", "JAL": "Japan Airlines", "VLG": "Vueling", "UPS": "UPS Airlines",
    "AUA": "Austrian Airlines", "ANZ": "Air New Zealand", "QFA": "Qantas",
    "PDT": "Piedmont Airlines", "UAE": "Emirates", "VOZ": "Virgin Australia",
    "EJU": "easyJet Europe", "QTR": "Qatar Airways", "FDX": "FedEx Express",
    "JZA": "Jazz Aviation", "GJS": "GoJet Airlines", "AIC": "Air India",
    "ITY": "ITA Airways", "JST": "Jetstar", "FIN": "Finnair", "TAP": "TAP Air Portugal",
    "IBE": "Iberia", "KAL": "Korean Air", "CPA": "Cathay Pacific", "AEE": "Aegean Airlines",
    "EWG": "Eurowings", "SIA": "Singapore Airlines", "TAM": "LATAM Brasil",
    "LOT": "LOT Polish Airlines", "KLC": "KLM Cityhopper", "EIN": "Aer Lingus",
    "AMX": "Aeroméxico", "QXE": "Horizon Air", "ANE": "Air Nostrum",
    "QLK": "QantasLink", "NOZ": "Norwegian", "ASH": "Mesa Airlines", "GLO": "GOL",
    "ROU": "Air Canada Rouge", "EVA": "EVA Air", "CAL": "China Airlines",
    "THA": "Thai Airways", "AEA": "Air Europa", "WZZ": "Wizz Air", "CFG": "Condor",
    "APJ": "Peach Aviation", "MXY": "Breeze Airways", "AVA": "Avianca",
    "ETD": "Etihad Airways", "TVF": "Transavia France", "DLA": "Air Dolomiti",
    "SHT": "BA CityFlyer", "HVN": "Vietnam Airlines", "VJC": "Vietjet Air",
    "BAV": "Bamboo Airways", "CSN": "China Southern", "CES": "China Eastern",
    "CCA": "Air China", "AIQ": "Thai AirAsia", "CEB": "Cebu Pacific",
    "AXM": "AirAsia", "MAS": "Malaysia Airlines", "GIA": "Garuda Indonesia",
    "PAL": "Philippine Airlines", "AAR": "Asiana Airlines", "SVA": "Saudia",
    "ELY": "El Al", "MSR": "EgyptAir", "ETH": "Ethiopian Airlines", "ICE": "Icelandair",
    "BEL": "Brussels Airlines", "AZU": "Azul", "ARG": "Aerolíneas Argentinas",
    "LAN": "LATAM Airlines", "CMP": "Copa Airlines", "VIR": "Virgin Atlantic",
    "HAL": "Hawaiian Airlines", "NKS": "Spirit Airlines", "AAY": "Allegiant Air",
    "SCX": "Sun Country",
    # Mã IATA 2 ký tự trong lịch bay ACV (mạng nội địa Việt Nam)
    "VN": "Vietnam Airlines", "VJ": "Vietjet Air", "QH": "Bamboo Airways", "VU": "Vietravel Airlines",
    "0V": "VASCO", "BL": "Pacific Airlines", "9G": "Sun PhuQuoc Airways", "GTI": "Atlas Air", "CLX": "Cargolux", "BCS": "DHL (EAT Leipzig)",
}


def airline_name(code: str) -> str:
    return AIRLINES.get(code, code)
