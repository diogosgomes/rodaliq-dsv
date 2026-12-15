# Rodaliq DSV (ambiente de desenvolvimento)

Não é o Rodaliq real. Só dados de teste. Nada aqui toca a produção.

## O que tem
- O esquema do banco e a função de servidor do DSV ficam fora deste repositório (arquivos privados).
- `build_dsv.py` gera o app do DSV a partir do app da produção (com travas). Config em `dsv.config.json`
  (modelo: `dsv.config.example.json`).

## Regras
- O DSV não tem e-mail real, nem avisos no aparelho, nem robô de backup.
- As funções `rodaliq_push_alerta`, `rodaliq_push_cfg` e `rodaliq_robo_ping` são inertes no DSV (06).
- Chave secreta, senha e token nunca entram neste repositório.
