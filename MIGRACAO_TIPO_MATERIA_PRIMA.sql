USE fernando;

-- Executar uma única vez no banco de dados do Hefesto's Stock.
-- Classifica cada matéria-prima para permitir a montagem do produto final.
ALTER TABLE materia_prima
    ADD COLUMN tipo_materia_prima VARCHAR(200) NULL AFTER nome_materia_prima;

-- Valores esperados: capa, miolo ou adereço.
