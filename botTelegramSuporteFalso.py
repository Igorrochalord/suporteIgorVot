from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    CallbackQueryHandler
)

import urllib.parse
from dotenv import load_dotenv
import os
import re
import matplotlib.pyplot as plt
import io
import datetime

load_dotenv()

TOKEN = os.getenv('BOT_TOKEN')
ID_GRUPO_SUPORTE = os.getenv('ID_GRUPO_SUPORTE')

solicitacoes_suporte = 0
limpezas_cache = 0
usuarios_unicos = set()
uso_por_horario = {
    "Madrugada (0h-5h59)": 0,
    "Manhã (6h-11h59)": 0,
    "Tarde (12h-17h59)": 0,
    "Noite (18h-23h59)": 0
}

def escape_markdown(text):
    if not text:
        return text
    escape_chars = '_*[]()~`>#+-=|{}.!'
    return ''.join(f'\\{char}' if char in escape_chars else char for char in text)

def limpar_url(url):
    parsed = urllib.parse.urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"

def criar_menu_principal():
    return ReplyKeyboardMarkup([
        [KeyboardButton("🧹 limpar Cache")],
        [KeyboardButton("🆘 solicitar Suporte")]
    ], resize_keyboard=True)

def rastrear_uso(update: Update):
    global usuarios_unicos, uso_por_horario
    if update.effective_user:
        usuarios_unicos.add(update.effective_user.id)
    hora_atual = datetime.datetime.now().hour
    if 0 <= hora_atual < 6:
        uso_por_horario["Madrugada (0h-5h59)"] += 1
    elif 6 <= hora_atual < 12:
        uso_por_horario["Manhã (6h-11h59)"] += 1
    elif 12 <= hora_atual < 18:
        uso_por_horario["Tarde (12h-17h59)"] += 1
    else:
        uso_por_horario["Noite (18h-23h59)"] += 1

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rastrear_uso(update)
    await update.message.reply_text(
        "🔧 *menu principal* - escolha uma opção:",
        reply_markup=criar_menu_principal(),
        parse_mode="Markdown"
    )

# --- Nova função `handle_message` para lidar com fotos e texto ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global limpezas_cache
    rastrear_uso(update)
    text = update.message.text.strip() if update.message.text else ""
    photo = update.message.photo if update.message.photo else None
    
    # Se o usuário está esperando uma descrição para o suporte
    if context.user_data.get("esperando_suporte"):
        # Salva o ID do usuário original
        context.user_data["origem_user_id"] = update.effective_user.id
        
        # Salva a descrição (caption da foto ou texto normal)
        context.user_data["msg_suporte"] = update.message.caption if update.message.caption else text

        # Salva a foto, se existir
        if photo:
            context.user_data["foto_suporte"] = photo[-1].file_id
        else:
            context.user_data["foto_suporte"] = None
        
        teclado_setor = InlineKeyboardMarkup([
            [InlineKeyboardButton("direção geral", callback_data="setor_direcao_geral")],
            [InlineKeyboardButton("redação", callback_data="setor_redacao")],
            [InlineKeyboardButton("consultoria de qualidade e melhoria de texto", callback_data="setor_consultoria")],
            [InlineKeyboardButton("infografia", callback_data="setor_infografia")],
            [InlineKeyboardButton("novas mídias", callback_data="setor_novas_midias")],
            [InlineKeyboardButton("fotografia", callback_data="setor_fotografia")],
            [InlineKeyboardButton("projetos especiais", callback_data="setor_projetos_especiais")],
            [InlineKeyboardButton("desenvolvimento & tecnologia", callback_data="setor_desenvolvimento")],
            [InlineKeyboardButton("administração", callback_data="setor_administracao")],
            [InlineKeyboardButton("comercial", callback_data="setor_comercial")]
        ])
        
        await update.message.reply_text(
            "🏢 Selecione o setor relacionado:",
            reply_markup=teclado_setor
        )
        context.user_data["esperando_suporte"] = False

    # Restante da lógica de limpeza de cache permanece a mesma
    elif text == "🧹 limpar Cache":
        await update.message.reply_text(
            "📎 Cole o(s) link(s) que deseja limpar o cache (um por linha, separados por espaço ou vírgula):",
            reply_markup=criar_menu_principal()
        )
        context.user_data["esperando_url"] = True

    elif text == "🆘 solicitar Suporte":
        await update.message.reply_text(
            "📝 Descreva seu problema ou solicitação, e se preferir, anexe uma imagem:",
            reply_markup=criar_menu_principal()
        )
        context.user_data["esperando_suporte"] = True

    elif context.user_data.get("esperando_url"):
        try:
            urls = re.split(r'[,\s]+', text)
            urls = [u.strip() for u in urls if u.strip()]

            urls_limpos = []
            botoes = []

            for url in urls:
                try:
                    url_limpo = limpar_url(url)
                    urls_limpos.append(url_limpo)
                    botoes.append([InlineKeyboardButton("🔗 Abrir", url=url_limpo)])
                except Exception:
                    continue

            if not urls_limpos:
                await update.message.reply_text(
                    "❌ Nenhum link válido foi identificado.",
                    reply_markup=criar_menu_principal()
                )
            else:
                limpezas_cache += len(urls_limpos)
                texto_urls = "\n".join(f"🔗 {url}" for url in urls_limpos)

                await update.message.reply_text(
                    f"🧹 *Cache limpo com sucesso!*\n\n"
                    f"{texto_urls}\n\n"
                    "⏳ Aguarde 5-10 minutos para refletir as alterações.",
                    reply_markup=InlineKeyboardMarkup(botoes),
                    parse_mode="Markdown"
                )

            await update.message.reply_text(
                "Escolha outra opção:",
                reply_markup=criar_menu_principal()
            )
            context.user_data["esperando_url"] = False

        except Exception:
            await update.message.reply_text(
                "❌ Ocorreu um erro ao processar os links. Tente novamente.",
                reply_markup=criar_menu_principal()
            )
            context.user_data["esperando_url"] = False
# --- Fim da nova função `handle_message` ---

# --- Nova função `handle_setor` para enviar fotos ---
async def handle_setor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global solicitacoes_suporte
    rastrear_uso(update)
    query = update.callback_query
    await query.answer()

    setor = query.data.replace("setor_", "")
    mensagem = escape_markdown(context.user_data.get("msg_suporte", "Sem descrição"))
    foto_id = context.user_data.get("foto_suporte")
    usuario = query.from_user
    origem_user_id = context.user_data.get("origem_user_id")

    username = escape_markdown(f"@{usuario.username}" if usuario.username else "(sem username)")
    nome_usuario = escape_markdown(usuario.full_name)
    setor_escape = escape_markdown(setor)
    
    solicitacoes_suporte += 1

    texto_mensagem = (
        f"📢 *Nova solicitação de suporte*\n\n"
        f"👤 *Usuário:* {nome_usuario} ({username})\n"
        f"📛 *Setor:* {setor_escape}\n"
        f"📝 *Mensagem:* {mensagem}"
    )
    
    teclado_confirmacao = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Confirmar", callback_data=f"confirmar_{origem_user_id}"),
         InlineKeyboardButton("❌ Negar", callback_data=f"negar_{origem_user_id}")]
    ])
    
    try:
        if foto_id:
            await context.bot.send_photo(
                chat_id=ID_GRUPO_SUPORTE,
                photo=foto_id,
                caption=texto_mensagem,
                parse_mode="Markdown",
                reply_markup=teclado_confirmacao
            )
        else:
            await context.bot.send_message(
                chat_id=ID_GRUPO_SUPORTE,
                text=texto_mensagem,
                parse_mode="Markdown",
                reply_markup=teclado_confirmacao
            )
        await query.edit_message_text("✅ Solicitação enviada com sucesso!")

        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text="Escolha outra opção:",
            reply_markup=criar_menu_principal()
        )
    except Exception as e:
        print(f"Erro ao enviar mensagem: {e}")
        await query.edit_message_text("❌ Ocorreu um erro ao enviar sua solicitação. Por favor, tente novamente.")
# --- Fim da nova função `handle_setor` ---

async def handle_confirmacao(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    dados = query.data.split('_')
    acao = dados[0]
    user_id_origem = dados[1]
    
    mensagem_resposta = ""
    
    if acao == "confirmar":
        mensagem_resposta = "✅ *Sua solicitação de suporte está em verificação.* A equipe entrará em contato em breve."
        texto_edicao_suporte = "✅ Confirmado pelo suporte!"
    elif acao == "negar":
        mensagem_resposta = "❌ *Sua solicitação de suporte foi negada.* Por favor, entre em contato com a equipe para mais informações."
        texto_edicao_suporte = "❌ Negado pelo suporte."
        
    try:
        await context.bot.send_message(
            chat_id=user_id_origem,
            text=mensagem_resposta,
            parse_mode="Markdown"
        )
        await query.edit_message_text(f"Solicitação ({texto_edicao_suporte})")
        
    except Exception as e:
        print(f"Erro ao enviar mensagem de confirmação para o usuário: {e}")
        await query.edit_message_text("❌ Não foi possível enviar a mensagem de confirmação para o usuário.")

async def relatorio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if solicitacoes_suporte == 0 and limpezas_cache == 0 and len(usuarios_unicos) == 0:
        await update.message.reply_text("Ainda não há dados para gerar o relatório.")
        return

    labels = ['Solicitações de Suporte', 'Links de Cache Limpos']
    counts = [solicitacoes_suporte, limpezas_cache]
    colors = ['#ff9999', '#66b3ff']

    fig1, ax1 = plt.subplots()
    ax1.pie(counts, labels=labels, autopct='%1.1f%%', startangle=90, colors=colors)
    ax1.axis('equal')
    plt.title('Estatísticas de Uso do Bot')

    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close(fig1)

    await update.message.reply_photo(photo=buf)

    texto_relatorio = (
        f"📊 *Relatório de Uso do Bot*\n\n"
        f"👥 *Usuários únicos:* `{len(usuarios_unicos)}`\n"
        f"🆘 *Solicitações de Suporte:* `{solicitacoes_suporte}`\n"
        f"🧹 *Links de Cache Limpos:* `{limpezas_cache}`\n\n"
        f"⏰ *Uso por Período do Dia:*\n"
    )
    for periodo, contagem in uso_por_horario.items():
        texto_relatorio += f"- {periodo}: `{contagem}`\n"
    
    await update.message.reply_text(
        texto_relatorio,
        parse_mode="Markdown"
    )

def main():
    if not TOKEN or not ID_GRUPO_SUPORTE:
        raise ValueError("As variáveis de ambiente BOT_TOKEN e ID_GRUPO_SUPORTE devem ser configuradas!")

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("relatorio", relatorio))
    # Altere o MessageHandler para ouvir tanto texto quanto fotos
    app.add_handler(MessageHandler(filters.TEXT | filters.PHOTO & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(handle_setor, pattern="^setor_"))
    app.add_handler(CallbackQueryHandler(handle_confirmacao, pattern="^(confirmar|negar)_"))

    print("Bot iniciado...")
    app.run_polling()

if __name__ == "__main__":
    main()