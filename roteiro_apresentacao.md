# Roteiro de Apresentação: Monitor de Rede Local (App Scann)

Este documento contém o resumo técnico e descritivo do projeto, ideal para ser utilizado como base em apresentações. Ele detalha as tecnologias, o fluxo de funcionamento e os pontos mais importantes do código-fonte.

---

## 1. Visão Geral do Projeto
O **App Scann** é uma aplicação web para monitoramento de redes locais. Ele rastreia e identifica dispositivos conectados à rede Wi-Fi ou cabeada em tempo real, fornecendo informações como Endereço IP, Endereço MAC, Status (Online/Offline) e o horário da última conexão. A ferramenta conta com autenticação de usuários, logs de auditoria, e sistema de organização por grupos.

## 2. Stack Tecnológico (Tecnologias Utilizadas)

O projeto foi construído separando as responsabilidades de *Back-end* e *Front-end*, mas trabalhando de maneira harmônica em um modelo monolítico.

### Linguagens e Ferramentas
- **Python 3:** Linguagem principal do Back-end. Responsável por toda a lógica de rede, banco de dados e rotas web.
- **HTML5, CSS3 (Vanilla) e JavaScript:** Formam o Front-end. A interface utiliza o design *Glassmorphism* (efeito de vidro translúcido).
- **SQLite:** Banco de dados relacional embutido. Ideal para a portabilidade da aplicação, pois armazena os dados localmente em um único arquivo `.db`.

### Principais Bibliotecas (Libs)
- **Flask:** Micro-framework web em Python utilizado para servir a aplicação (HTML) e criar os *endpoints* (APIs).
- **SQLAlchemy:** O ORM (Object-Relational Mapper) usado para comunicar o Python com o banco de dados SQLite sem a necessidade de escrever código SQL puro.
- **Scapy:** Poderosa biblioteca Python de manipulação de rede. Utilizada aqui para disparar pacotes `ARP` (Address Resolution Protocol) e ler as respostas, descobrindo os dispositivos rapidamente.
- **Bootstrap 5:** Framework CSS de componentes visuais, utilizado para tornar a tela responsiva (adaptação para celulares/desktops) e alinhar os elementos rapidamente.

---

## 3. Harmonia e Fluxo de Funcionamento

1. **A Descoberta (O "Cérebro"):** Um processo em segundo plano (Thread) em Python fica constantemente monitorando a placa de rede utilizando a biblioteca `Scapy`. Ele envia um "grito" (Broadcast ARP) para a rede, perguntando *"Quem está aí?"*.
2. **O Armazenamento:** Quando os celulares ou computadores respondem enviando seus IPs e MACs, o Python recebe isso e usa o `SQLAlchemy` para salvar essas informações no `SQLite`. O MAC Address é utilizado como a "identidade única" do aparelho.
3. **A Exibição (A "Cara"):** O usuário abre o navegador e acessa o `Flask`. O Flask lê o banco de dados e empacota tudo na interface visual bonita em HTML.
4. **O Tempo Real:** Pelo Front-end, o JavaScript fica rodando a função `fetch()` em segundo plano (via AJAX) para uma API do Flask. Se o servidor relatar que alguém novo conectou (ou desconectou), o JS instantaneamente faz um sino tocar e a tela atualizar sozinha.

---

## 4. Principais Linhas e Funções do Código

Durante a apresentação, você pode focar nestas 4 funções-chave que são o coração do software:

### A) A Varredura de Rede (Scapy)
Arquivo: `scanner.py`
```python
def scan_network():
    # Cria uma requisição ARP para descobrir dispositivos na sub-rede inteira (ex: 192.168.1.0/24)
    arp_request = ARP(pdst=ip_range)
    # Define o pacote de broadcast Ethernet
    broadcast = Ether(dst="ff:ff:ff:ff:ff:ff")
    arp_request_broadcast = broadcast/arp_request
    
    # Envia o pacote e aguarda a resposta (srp)
    answered_list = srp(arp_request_broadcast, timeout=1, verbose=False)[0]
```
> **Por que é importante?** É esta função que mapeia e encontra todos os aparelhos conectados no roteador em questão de 1 a 2 segundos.

### B) O Monitoramento Ininterrupto (Threading)
Arquivo: `app.py`
```python
def background_scanner():
    while True:
        # Puxa as configurações de tempo e executa a varredura
        found_devices = scan_network()
        
        # Compara com o banco de dados para ver quem desconectou
        for dev in all_devices:
            if dev.mac not in found_macs and dev.is_online:
                dev.is_online = False # Marca como Offline se sumiu da rede
                
        # Atualiza quem está Online ou adiciona dispositivos novos
        for device_data in found_devices:
            # Lógica de salvar/atualizar
```
> **Por que é importante?** Esta função roda em uma "Thread" paralela. Graças a ela (e ao loop infinito `while True`), o sistema se mantém atualizando os status e logs sem que o site trave.

### C) Persistência de Dados (ORM - Banco de Dados)
Arquivo: `models.py`
```python
class Device(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mac = db.Column(db.String(17), unique=True, nullable=False)
    ip = db.Column(db.String(15), nullable=False)
    hostname = db.Column(db.String(100), nullable=True) 
    is_online = db.Column(db.Boolean, default=True)
    group_name = db.Column(db.String(50), default='Geral')
```
> **Por que é importante?** A estrutura acima mostra a elegância do SQLAlchemy. Criamos a tabela do banco de dados utilizando conceitos simples de Orientação a Objetos. O MAC `unique=True` garante que não haverá duplicidade de dispositivos.

### D) O "Pulsar" do Front-end (JavaScript)
Arquivo: `templates/index.html` (Tag `<script>`)
```javascript
function checkEvents() {
    // Faz uma requisição silenciosa na API do servidor de 5 em 5 segundos
    fetch(`/api/events?last_check=${lastCheckTime}`)
    .then(res => res.json())
    .then(events => {
        if (events.length > 0) {
            // Se houver novidades, mostra a notificação flutuante e toca o som!
            events.forEach(event => {
                showToast(event.action, event.details);
                playBeep(event.action);
            });
            // Recarrega a página automaticamente para exibir os novos dados
            setTimeout(() => location.reload(), 3000); 
        }
    })
}
setInterval(checkEvents, 5000);
```
> **Por que é importante?** Garante que usuários administrativos não precisem apertar F5 repetidamente. O JS traz a sensação de que a tela é "Vira", reagindo instantaneamente a quedas ou conexões na rede.

### E) Segurança e Controle de Acesso (RBAC)
Arquivo: `app.py`
```python
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function
```
> **Por que é importante?** A arquitetura utiliza o conceito de **Role-Based Access Control (RBAC)**. O Decorator `@admin_required` restringe o acesso de funções sensíveis (como escaneamento forçado ou remoção de dispositivos). Sem ele, a aplicação não teria proteção contra manipulação por usuários não autorizados.

---

## 5. Conclusão da Apresentação
Para finalizar sua apresentação, mencione o **objetivo final da aplicação**: entregar uma ferramenta administrativa para redes locais que seja **tão segura e eficiente no back-end (Python/Scapy) quanto é moderna, responsiva e agradável de usar no front-end**. A harmonia dessas linguagens com o banco em SQLite simplificou a infraestrutura, resultando em um software leve e plug-and-play.
