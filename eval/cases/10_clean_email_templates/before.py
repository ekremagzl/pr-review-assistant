from string import Template

WELCOME = Template("Merhaba $name, hesabınız oluşturuldu.")
RESET = Template("Merhaba $name, şifre sıfırlama bağlantınız: $link")


def render_welcome(name):
    return WELCOME.substitute(name=name)


def render_reset(name, link):
    return RESET.substitute(name=name, link=link)
