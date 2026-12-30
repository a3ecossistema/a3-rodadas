-- Banco do motor de autonomia temporal e economica da A3.
-- Cada registro carrega data, origem, identificador e estado de verificacao.
-- Estados possiveis: medido | nao_verificado | hipotese | simulado.
-- Campo sem dado fica NULL. Zero so entra quando zero foi medido.

PRAGMA journal_mode = DELETE;

CREATE TABLE IF NOT EXISTS cycles (
  id TEXT PRIMARY KEY,            -- ciclo-<numero do pedido>
  pedido INTEGER, nome TEXT,
  inicio TEXT, fim TEXT, duracao_min REAL,
  espera_min REAL, coordenacao_min REAL, producao_min REAL,
  execucao INTEGER,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS connections (
  id TEXT PRIMARY KEY, nome TEXT, tipo TEXT, status TEXT,
  desde TEXT, depende_de TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, tipo TEXT, referencia TEXT, quando TEXT, descricao TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS time_logs (
  id TEXT PRIMARY KEY, ciclo_id TEXT, conexao_id TEXT, tipo TEXT, -- Tr | Tg | To
  minutos REAL, janela_h INTEGER, quando TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS friction (
  id TEXT PRIMARY KEY, ciclo_id TEXT,
  espera_min REAL, coordenacao_min REAL, duracao_min REAL,
  f REAL, faixa TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS dependencies (
  id TEXT PRIMARY KEY, de TEXT, para TEXT, tipo TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS simulations (
  id TEXT PRIMARY KEY, tipo TEXT, parametros TEXT, resultado TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, criado_em TEXT
);

CREATE TABLE IF NOT EXISTS decisions (
  id TEXT PRIMARY KEY, quando TEXT, decisao TEXT, motivo TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence (
  id TEXT PRIMARY KEY, sobre TEXT, url TEXT, medido_em TEXT, valor TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS revenue (
  id TEXT PRIMARY KEY, quando TEXT, valor_brl REAL, fonte TEXT, comprovado INTEGER,
  estado TEXT NOT NULL, origem TEXT NOT NULL, verificado_em TEXT
);

CREATE TABLE IF NOT EXISTS commands (
  id TEXT PRIMARY KEY, quando TEXT, comando TEXT, resposta TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS metrics (
  id TEXT PRIMARY KEY, nome TEXT, valor REAL, unidade TEXT, janela TEXT,
  estado TEXT NOT NULL, origem TEXT NOT NULL, medido_em TEXT
);
