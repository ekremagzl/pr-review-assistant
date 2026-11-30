from string import Template

TEMPLATES = {
    "welcome": Template("Merhaba $name, hesabınız oluşturuldu."),
    "reset": Template("Merhaba $name, şifre sıfırlama bağlantınız: $link"),
    "order_shipped": Template("Merhaba $name, $order_id numaralı siparişiniz kargoya verildi."),
}


def render(template_name: str, **values: str) -> str:
    try:
        template = TEMPLATES[template_name]
    except KeyError:
        raise ValueError(f"Bilinmeyen e-posta şablonu: {template_name}") from None
    return template.substitute(**values)


def render_welcome(name):
    return render("welcome", name=name)


def render_reset(name, link):
    return render("reset", name=name, link=link)


def render_order_shipped(name, order_id):
    return render("order_shipped", name=name, order_id=order_id)
