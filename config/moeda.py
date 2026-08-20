"""Formatação de valores monetários em Kwanza (AOA)."""


def format_kz(valor: float) -> str:
    """
    Formata um número no padrão usado em Angola: milhar com ponto,
    decimais com vírgula. Ex: 125000.5 -> '125.000,50 Kz'
    """
    texto = f"{valor:,.2f}"
    # troca separadores: vírgula (milhar) <-> ponto (decimal)
    texto = texto.replace(",", "TEMP").replace(".", ",").replace("TEMP", ".")
    return f"{texto} Kz"
