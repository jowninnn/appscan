# Documentação Técnica: Netwatch (App Scann)

Este documento detalha a arquitetura técnica, as linguagens de programação, o sistema de banco de dados e as estratégias de integração utilizadas no desenvolvimento do Netwatch.

---

## 1. Linguagens Utilizadas

O ecossistema do Netwatch é construído sobre uma combinação de linguagens modernas que equilibram performance de baixo nível com agilidade de desenvolvimento web.

### 1.1 Backend: Python 3
- **Papel**: É o motor principal da aplicação. Gerencia a lógica de negócio, o processamento de pacotes de rede e a comunicação com o sistema operacional.
- **Bibliotecas Chave**:
    - **Flask**: Utilizado como micro-framework para servir a interface web e gerenciar rotas de API.
    - **Scapy**: Biblioteca de manipulação de pacotes usada para realizar varreduras ARP (Address Resolution Protocol) em tempo real, permitindo identificar dispositivos na rede local de forma rápida e precisa.
    - **Speedtest-cli**: Integrada para realizar testes métricos de velocidade de conexão (Download/Upload).
    - **Threading**: Utilizada para manter o escaneador de rede rodando em segundo plano sem travar a interface do usuário.

### 1.2 Frontend: HTML5, CSS3 e JavaScript
- **HTML5**: Estrutura semântica das páginas, utilizando o motor de templates **Jinja2** para injeção dinâmica de dados do Python.
- **CSS3 (Vanilla)**: Utilizado para criar uma interface customizada com estética "Cyberpunk". Implementa variáveis globais para suporte a temas (Dark/Light), Glassmorphism (efeito de vidro), e animações fluidas.
- **JavaScript (ES6+)**: Orquestra a interatividade do lado do cliente, utilizando **AJAX/Fetch API** para atualizações em tempo real (como o status online/offline dos dispositivos) sem recarregar a página.

### 1.3 Banco de Dados: SQL
- **Dialeto**: SQL padrão mediado pelo ORM **SQLAlchemy**, que permite interagir com o banco de dados utilizando objetos Python, aumentando a segurança contra SQL Injection.

---

## 2. Banco de Dados

O sistema utiliza o **SQLite 3** como motor de persistência, escolhido por ser leve, transacional (ACID) e não exigir um servidor de banco de dados separado, o que facilita o portabilidade e o deploy da aplicação.

### Principais Tabelas:
- **`User`**: Armazena credenciais (com senhas criptografadas via Hash), níveis de permissão (Admin/Normal) e preferências visuais (tema e volume).
- **`Device`**: O coração do monitoramento. Guarda o endereço MAC, IP, Fabricante (Vendor), Hostname customizado, Latência e o último momento em que o dispositivo foi visto na rede.
- **`DeviceGroup`**: Permite a organização lógica dos dispositivos em categorias (ex: "Servidores", "Câmeras", "Celulares").
- **`AuditLog`**: Registro histórico de todas as ações importantes realizadas no sistema para fins de segurança e auditoria.
- **`SpeedtestResult`**: Armazena o histórico dos testes de velocidade de internet realizados.
- **`AppConfig`**: Centraliza as configurações do sistema, como intervalo de scan e URLs de Webhooks.

---

## 3. Front End

O frontend do Netwatch foi projetado para ser intuitivo, visualmente impactante e extremamente funcional.

- **Estética Cyberpunk**: Uso de fontes especializadas (**Orbitron**, **Share Tech Mono**), neons, contrastes profundos e elementos de interface translúcidos.
- **Design Responsivo**: Utilização do framework **Bootstrap 5** em conjunto com CSS customizado para garantir que a interface se adapte a diferentes tamanhos de tela.
- **Micro-interações e Sons**: Feedback visual imediato e notificações sonoras dinâmicas geradas via **Web Audio API** para alertar sobre mudanças de estado na rede.
- **Dashboard Analítico**: Apresentação gráfica da saúde da rede, distribuição de dispositivos por grupo e histórico de velocidade de internet.
- **Notificações em Tempo Real**: Sistema de alertas (popups) baseados no polling da API para notificar a entrada ou saída de dispositivos críticos.

---

## 4. Integração do Sistema

A integração entre os componentes é o que torna o Netwatch uma ferramenta robusta e eficiente.

### 4.1 Comunicação Backend-Frontend
- A integração ocorre via **API REST** interna. O frontend faz requisições para endpoints Python que processam os dados e retornam respostas em formato **JSON**.
- Para atualizações de status em tempo real, o frontend utiliza técnicas de **Polling** e **Server-Sent Events (SSE)**, garantindo que o usuário veja as mudanças na rede quase instantaneamente.

### 4.2 Monitoramento de Rede e Sistema Operacional
- O backend se integra ao hardware de rede através do **Scapy**, enviando requisições de baixo nível para a sub-rede.
- **WOL (Wake-on-LAN)**: Integração com protocolos de rede para enviar "Magic Packets" e despertar computadores desligados diretamente pela interface web.
- **Tabela ARP**: Em ambientes onde o Scapy é restrito, o sistema integra-se aos comandos nativos do OS (como `arp -a`) para obter informações de rede.

### 4.3 Integrações Externas (Webhooks)
- O Netwatch pode se integrar a serviços externos como **Discord** ou **Telegram**. Sempre que um evento crítico ocorre (como um novo dispositivo desconhecido entrando na rede), o Python dispara uma requisição HTTP para o Webhook configurado, estendendo o monitoramento para fora da aplicação web.

---

## 5. Fluxo de Funcionamento (Como Funciona)

O Netwatch opera em um ciclo contínuo de monitoramento e resposta, garantindo que o administrador esteja sempre ciente do estado da rede.

### 5.1 O Ciclo de Escaneamento
1. **Motor de Background**: Assim que o servidor inicia, uma thread secundária (escaneador de background) é disparada.
2. **Varredura Ativa**: O sistema envia pacotes ARP para todos os IPs da sub-rede. Dispositivos ativos respondem, revelando seu endereço MAC, IP e latência.
3. **Processamento de Dados**: O backend compara os resultados da varredura com o que já está salvo no banco de dados:
   - **Novo Dispositivo**: Se um MAC não for reconhecido, ele é catalogado como "Novo Dispositivo" e um alerta é enviado.
   - **Mudança de Status**: Se um dispositivo conhecido sumir do scan, seu status muda para "Offline". Se reaparecer, volta para "Online".
4. **Persistência**: Todas as mudanças de estado e horários de "última vez visto" são gravadas instantaneamente no SQLite.

### 5.2 Interface e Notificações
1. **Polling Dinâmico**: A interface web (frontend) consulta o servidor a cada poucos segundos em busca de novos eventos de sistema.
2. **Alertas em Tempo Real**: Se o servidor detectar uma queda ou entrada de dispositivo, o frontend recebe essa informação e dispara:
   - Um **Toast** (balão de notificação) no canto da tela.
   - Um **Beep sonoro** (se não estiver silenciado).
   - Uma atualização visual na tabela de dispositivos.
3. **Interação do Usuário**: O administrador pode interagir com os dados em tempo real, renomeando dispositivos, organizando-os em grupos ou disparando comandos manuais como o **Wake-on-LAN**.

---
*Documentação atualizada em 15 de Maio de 2026.*
