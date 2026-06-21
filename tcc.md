# Metodologia de Desenvolvimento e Pesquisa (TCC)

Esta seção descreve detalhadamente os métodos e procedimentos utilizados na realização deste projeto. Inclui a descrição dos materiais, técnicas de coleta de dados, processos de análise e as ferramentas utilizadas, fornecendo o embasamento técnico necessário para a replicação do sistema.

---

## 1. Materiais e Ferramentas Utilizadas

O desenvolvimento da solução foi fundamentado em uma pilha tecnológica focada em portabilidade, eficiência de rede e experiência do usuário:

- **Linguagem de Programação**: Python 3.12, escolhido pela sua robustez no tratamento de protocolos de rede e vasta disponibilidade de bibliotecas.
- **Micro-framework Web**: Flask, utilizado para a construção da interface administrativa e gestão das rotas de API.
- **Sistema de Banco de Dados**: SQLite 3, empregado para persistência de dados local sem a necessidade de serviços externos.
- **Bibliotecas de Rede**: 
    - **Scapy**: Para manipulação de pacotes ARP e ICMP.
    - **Speedtest-cli**: Para aferição de largura de banda.
- **Frontend**: HTML5 semântico, CSS3 (Vanilla) para estilização e JavaScript (ES6) para lógica assíncrona.

## 2. Técnicas de Coleta de Dados

A coleta de dados da infraestrutura de rede local é realizada através de um método híbrido de escaneamento ativo:

1.  **Varredura ARP (Address Resolution Protocol)**: O sistema dispara requisições ARP para todos os endereços IP dentro da máscara de sub-rede configurada. Esta técnica permite identificar dispositivos mesmo que estes possuam firewalls que bloqueiam pacotes ICMP (ping).
2.  **Resolução de Fabricante (OUI lookup)**: A partir dos três primeiros octetos do endereço MAC coletado, o sistema consulta uma base de dados local de identificadores de fabricantes (Organizationally Unique Identifier) para classificar o hardware.
3.  **Medição de Latência**: É realizado um cálculo de tempo de ida e volta (RTT) para determinar a resposta em milissegundos de cada host ativo.

## 3. Processos de Análise e Monitoramento

Os dados coletados passam por um fluxo de processamento lógico antes de serem apresentados ao usuário:

- **Diferenciação de Estados**: O software compara o resultado do escaneamento atual com o estado anterior armazenado no banco de dados. Se um identificador MAC presente na base não for detectado em três ciclos consecutivos, o sistema altera seu estado para "Offline".
- **Identificação de Novos Ativos**: Dispositivos cujos endereços MAC não constam na base de dados histórica são marcados com a tag "Novo Dispositivo", disparando gatilhos de notificação sonora e visual (Webhooks).
- **Auditoria**: Cada alteração de estado ou interação administrativa é registrada em uma tabela de logs imutáveis (`AuditLog`), permitindo a rastreabilidade cronológica dos eventos da rede.

## 4. Procedimentos para Replicação

Para replicar os resultados deste estudo e o funcionamento da ferramenta, os seguintes passos devem ser seguidos:

1.  **Preparação do Ambiente**: Instalação do interpretador Python e dos drivers de captura de pacotes (Npcap para Windows ou Libpcap para Linux).
2.  **Instalação de Dependências**: Execução do comando `pip install -r requirements.txt` para carregar as bibliotecas Flask, SQLAlchemy e Scapy.
3.  **Inicialização do Banco**: O sistema utiliza o SQLAlchemy para criar automaticamente o arquivo `network_monitor.db` na primeira execução, estabelecendo o esquema relacional.
4.  **Configuração de Privilégios**: Por se tratar de manipulação de pacotes de baixo nível (ARP), a aplicação deve ser executada com privilégios de Administrador/Root.

---
*Este documento serve como guia metodológico para a fundamentação teórica e técnica do projeto.*
