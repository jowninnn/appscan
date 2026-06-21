# Roteiro de Apresentação: Estrutura e Arquivos do Projeto (Netwatch)

Este documento foi criado especificamente para auxiliar em apresentações técnicas do código-fonte. Ele divide a aplicação em módulos e explica, de forma clara e didática, qual é o papel de cada arquivo na arquitetura do sistema.

---

## 1. Núcleo do Sistema (Back-end)
Estes são os arquivos executados no lado do servidor em Python. Eles compõem o cérebro da aplicação.

### 🐍 `app.py` (O Maestro)
- **O que faz:** É o arquivo principal (Ponto de Entrada). Ele inicializa o servidor web utilizando o framework **Flask**.
- **Principais responsabilidades:**
  - Define todas as **Rotas (Endpoints)** como `/`, `/login`, `/scan`, entre outras.
  - Possui a rotina `background_scanner()`, uma *Thread* separada que fica em *loop infinito* verificando a rede silenciosamente.
  - Controla as permissões com validadores (`@admin_required` e `@login_required`).

### 📡 `scanner.py` (O Motor de Busca)
- **O que faz:** Responsável estritamente por "farejar" a rede local.
- **Principais responsabilidades:**
  - Carrega a biblioteca **Scapy** para disparar pacotes físicos na rede (ARP).
  - Possui um método de backup inovador (`ping_sweep`), onde ele abre dezenas de conexões ao mesmo tempo (Threads) para testar os IPs caso a varredura primária falhe.
  - Verifica o provedor da placa de rede pelo MAC e mede a latência em ms.

### 🗄️ `models.py` (A Estrutura do Banco de Dados)
- **O que faz:** Dita as "regras" de armazenamento. Usa **SQLAlchemy** (um ORM) para que não precisemos escrever SQL manualmente.
- **Principais responsabilidades:**
  - Descreve as classes que se tornam tabelas: `User` (usuários), `Device` (aparelhos encontrados), `DeviceGroup` (grupos), e `AuditLog` (histórico de ações).

### ⚙️ `database.py` (O Conector)
- **O que faz:** Um arquivo minúsculo, mas essencial. Ele simplesmente cria a variável `db = SQLAlchemy()`. Isso existe para evitar *Imports Circulares* no Python, onde um arquivo tenta chamar o outro ao mesmo tempo.

---

## 2. Interface do Usuário (Front-end: Pasta `templates/`)
O Front-end do Netwatch foi desenvolvido utilizando Jinja2 (HTML dinâmico do Python) combinado com requisições JavaScript (AJAX).

### 🏠 `index.html` (A Tela Principal)
- **O que faz:** O painel onde o usuário gasta 90% do tempo.
- **Destaques da Apresentação:** É nesta tela que está o JavaScript responsável por atualizar os dados ao vivo (`fetch` silencioso na API a cada 5 segundos). Aqui também são renderizados os Modais para renomear e excluir computadores.

### 📊 `dashboard.html` (Análise Visual)
- **O que faz:** Fornece métricas de alto nível sobre a rede. Contém marcadores analíticos para exibir de forma visual quantos dispositivos estão online/offline e qual a distribuição deles por grupos.

### 👤 `login.html` e `forgot_password.html` (Controle de Entrada)
- **O que fazem:** Lidam com a autenticação. O destaque aqui é o método de recuperação anti-fraude: um usuário não reseta por e-mail, mas sim por uma *Chave de Criptografia* (Recovery Code) criada pelo próprio administrador, oferecendo máxima segurança.

### ⚙️ `settings.html` e `users.html` (Telas Administrativas)
- **O que fazem:** Onde o sistema se torna customizável.
  - O painel de Configuração ajusta o ritmo das varreduras em segundo plano e insere URLs externas de Webhook (como canais do Discord).
  - A gestão de Usuários aplica a hierarquia (níveis de permissões).

### 🔔 `notifications.html` e `logs.html` (Auditoria e Eventos)
- **O que fazem:** Históricos de vida do sistema.
  - **Notificações:** Exibe somente eventos de "Conexões" (quem entrou e saiu da rede).
  - **Logs:** Painel exclusivo para o Admin investigar ações de outros usuários (Ex: "Quem deletou o aparelho X?").

---

## 3. Identidade Visual (Pasta `static/`)
### 🎨 `style.css` (A Roupa do Sistema)
- **O que faz:** Pinta todo o esqueleto em HTML.
- **Destaques da Apresentação:** Construído com o conceito moderno de *Glassmorphism* (efeito de vidro translúcido). O uso de **Variáveis CSS** no topo do arquivo permite que as cores do sistema sejam padronizadas sem necessitar utilizar frameworks externos para a temática "Cyberpunk".

---

## 4. Distribuição e Utilitários (Arquivos Auxiliares)

### 📦 `netwatch.spec` (O Empacotador)
- **O que faz:** Funciona como o "Manual de Instruções" para o **PyInstaller**. Ele diz ao compilador como juntar todos os arquivos Python, os `templates/` (HTML) e os recursos estáticos (CSS) dentro de um único arquivo **Executável (`.exe`)**.

### 💿 `netwatch_installer.iss` (O Instalador Windows)
- **O que faz:** Um script lido pela ferramenta *Inno Setup*. Ele pega aquele `.exe` que criamos e envelopa numa tela azul padrão do Windows do tipo "Avançar > Avançar > Instalar", facilitando a vida do usuário final e adicionando atalhos na Área de Trabalho.

### 📋 `requirements.txt`
- **O que faz:** Uma lista de compras. Ao digitar `pip install -r requirements.txt`, o Python baixa as exatas versões das bibliotecas necessárias (Flask, Scapy, etc) para rodar o código-fonte em modo desenvolvimento.

---

## Dica para a Apresentação:
Se alguém perguntar **"Como todos esses arquivos conversam?"**, você pode explicar de forma simples:
> *"O `app.py` é o maestro. Ele contrata o `scanner.py` para buscar dados fisicamente e guarda as anotações no banco de dados regido pelo `models.py`. Quando um usuário abre o navegador, o `app.py` lê os dados guardados, formata eles dentro do `index.html` usando a beleza do `style.css`, e entrega a tela pronta!"*
