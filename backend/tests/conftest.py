"""Os testes rodam sem rede e sem gastar crédito: mock na API da Quantum e no LLM.

O load_dotenv do config.py não sobrescreve variáveis que já existem, então basta defini-las
antes do primeiro import do config.
"""

import os

os.environ["QUANTUM_API_MODE"] = "mock"
os.environ["LLM_PROVIDER"] = "mock"
