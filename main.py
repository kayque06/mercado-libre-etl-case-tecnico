"""Ponto de entrada do ETL."""

import sys
from src.config_loader import ConfigLoader
from src.exceptions import ETLException
from src.extract import Extractor
from src.load import Loader
from src.transform import Transformer


def run_pipeline():
    config = ConfigLoader()
    settings = config.load_settings()
    mode = settings["source"]["mode"]
    print("=" * 60)
    print("MERCADO LIBRE ETL")
    print(f"Fonte configurada: {mode}")
    print(f"Dados sintéticos: {'sim' if mode == 'file' else 'não'}")
    if mode == "file":
        print("Motivo: execução demonstrativa sem Access Token válido.")
        print("Evidência: result/api_validation.json")
    print("=" * 60)
    with Extractor(config_loader=config) as extractor:
        extracted = extractor.extract()
    dataframe = Transformer(config_loader=config).transform(extracted)
    loader = Loader(settings)
    loaded = loader.load(dataframe)
    result_path = f"{settings['result']['directory']}/{settings['result']['file_name']}"
    print(f"Publicações extraídas: {len(extracted.get('items', {}))}")
    print(f"Registros transformados: {len(dataframe)}")
    print(f"Arquivo final: {result_path}")
    print(f"Registros carregados no BigQuery: {loaded}")
    return {"extracted": len(extracted.get("items", {})), "transformed": len(dataframe), "loaded": loaded}


def main():
    try:
        run_pipeline()
        return 0
    except ETLException as error:
        print(f"Erro controlado: {error}")
        return 1
    except Exception as error:
        print(f"Erro inesperado: {type(error).__name__}: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
