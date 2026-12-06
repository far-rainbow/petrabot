''' PetraBot Telegram bot logic | v.2.12 [30.04.2023] '''
import os
import sys
import time
import subprocess
import asyncio
import logging
import telebot
from telebot.async_telebot import AsyncTeleBot
from telebot.types import (
    BotCommand,
    BotCommandScopeDefault,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllChatAdministrators,
)
import httpx
from dotenv import load_dotenv
import psutil

from img import Img
import db

from messages import START_MESSAGE,HELP_MESSAGE

logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO').upper(),
    format='%(asctime)s %(levelname)s [%(name)s] %(message)s')
logger = logging.getLogger(__name__)

# debug info
print(f'Bot start: v.{time.time()}\n')

# get env vars
load_dotenv()

VERSION = '1.1'
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
IMG_PATH = ROOT_DIR + '/img/'
IMG_PATH_SPEC = ROOT_DIR + '/tih/'
AUDIO_PATH = ROOT_DIR + '/audio/'
AUDIO_FILE = 'Dual_Crew_Shining_and_Desire.flac'
VIDEO_PATH = ROOT_DIR + '/frames/'
API_TOKEN = os.environ['API_TOKEN']
#GRP_TOKEN = os.environ['GRP_TOKEN']
PROXYNUM = 32
THREADNUM = psutil.cpu_count(logical = True)
WIN32 = bool(sys.platform == 'win32')

BOT = AsyncTeleBot(API_TOKEN)
SESSION = db.get_session('sqlite:///db/petrabot.db')
images = Img(VIDEO_PATH,AUDIO_PATH,IMG_PATH,IMG_PATH_SPEC)


def finder(uid, cmd=''):
    ''' find fortune via shell subprocess script '''
    if not WIN32:
        try:
            fortune = subprocess.check_output(
                ['%s/finder.sh' % ROOT_DIR, '%s' % uid, '%s' % cmd.lower()])
        except subprocess.SubprocessError:
            fortune = subprocess.check_output(
                ['/usr/games/fortune', 'ru', '/usr/share/games/fortunes/'])
    else:
        fortune = f'This is Windows OS.\nNo fortune found...\n{START_MESSAGE}'
    return fortune


async def get_face():
    ''' fetch a randomly generated face image '''
    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
                      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
        'Referer': 'https://thispersondoesnotexist.com/',
    }
    async with httpx.AsyncClient(http2=True, headers=headers, timeout=15.0,
                                 follow_redirects=True) as sess:
        result = await sess.get(
            url='https://thispersondoesnotexist.com/random-person.jpeg')
        result.raise_for_status()
        content_type = result.headers.get('content-type', '')
        if not content_type.startswith('image/'):
            raise ValueError(f'unexpected content type: {content_type!r}')
        if not result.content:
            raise ValueError('empty image response')
        return result.content


async def get_stats():
    ''' unused statistic method '''
    stats = '%s %s\n' % (sys.executable or sys.platform, sys.version)
    stats += f'unique users: {db.get_users_count(SESSION)}\n'
    #TODO: refact into sub stats cmd
    for name in db.get_user_names(SESSION):
        stats += f'{name[0]}\n'
    stats += f'VERSION: {VERSION}'
    return stats

def progress_text(percent):
    ''' render a 5-cell progress bar for 0/20/40/60/80/100% '''
    percent = int(percent)
    filled = max(0, min(5, percent // 20))
    return f'🎬 Video rendering: {percent}% ' + '█' * filled + '░' * (5 - filled)


@BOT.message_handler(commands=['help', 'start', 'stop', 'face', 'talk', 'stats', 'insta', 'instavideo'])
async def send_welcome(message):
    ''' BOT commands logic '''
    if message.chat.id > 0:
        custom_text = None
        answer = None
        cmd = message.text.split(' ')[0]
        try:
            arg = message.text.split(' ')[1]
            if arg == 'ct':
                custom_text = True
                words_list = message.text.split(' ')[2:]
                arg = ' '.join(_ for _ in words_list)
                print(f'CT: {arg}')
        except:
            arg = None
        if cmd == '/start':
            await BOT.reply_to(message, START_MESSAGE)
        elif cmd == '/help':
            await BOT.reply_to(message, HELP_MESSAGE)
        elif cmd == '/stop':
            await BOT.reply_to(message, 'Z-z-z-z...')
        elif cmd == '/face':
            try:
                face = await get_face()
            except Exception:
                logger.exception(
                    'Face fetch failed: user_id=%s username=%r chat_id=%s',
                    message.from_user.id, message.from_user.username,
                    message.chat.id)
                await BOT.reply_to(message, '⚠️ Face generation failed, please try again.')
            else:
                await BOT.send_photo(message.chat.id, face)
        elif cmd == '/talk':
            answer = finder(message.from_user.username)
            await BOT.reply_to(message, answer.decode('utf-8', 'ignore'))
        elif cmd == "/stats":
            answer = await get_stats()
            await BOT.reply_to(message, answer)
        elif cmd == "/insta":
            if arg is None:
                answer = finder(message.from_user.username)
            else:
                if custom_text is None:
                    answer = finder(message.from_user.username, arg)
                else:
                    answer = arg
            photo = await images.get_random_image_with_text(answer)
            await BOT.send_photo(message.chat.id, photo)
        elif cmd == "/instavideo":
            if arg is None:
                answer = finder(message.from_user.username)
            else:
                if custom_text is None:
                    answer = finder(message.from_user.username, arg)
                else:
                    answer = arg
            status = await BOT.reply_to(message, progress_text(0))

            async def update_progress(percent):
                try:
                    await BOT.edit_message_text(
                        progress_text(percent),
                        chat_id=status.chat.id,
                        message_id=status.message_id)
                except Exception as exc:
                    print(f'Progress update failed: {exc}')

            # bytes file
            video = None
            success = False
            stage = 'generation'
            try:
                video = await images.get_random_video_with_text(
                    answer,
                    frames_num=30,
                    framerate=25,
                    repeats=30,
                    blur_max=30,
                    rainbow=False,
                    flashing=True,
                    audiofile=AUDIO_FILE,
                    bounce=True,
                    bounce_k=1.025,
                    THREADNUM=THREADNUM,
                    progress_callback=update_progress)
                stage = 'upload'
                await BOT.send_video(message.chat.id, video)
                await update_progress(100)
                success = True
            except Exception:
                answer_for_log = (answer.decode('utf-8', 'ignore')
                                  if isinstance(answer, (bytes, bytearray))
                                  else answer)
                logger.exception(
                    'Video %s failed: user_id=%s username=%r chat_id=%s '
                    'cmd=%s arg=%r custom_text=%r answer=%r audio=%r',
                    stage, message.from_user.id, message.from_user.username,
                    message.chat.id, cmd, arg, custom_text, answer_for_log,
                    AUDIO_FILE)
                await BOT.reply_to(message, '⚠️ Video generation failed, please try again.')
                return
            finally:
                if video is not None:
                    video.close()
                # Keep the finished 100% status on success; remove it on error.
                if not success:
                    try:
                        await BOT.delete_message(status.chat.id, status.message_id)
                    except Exception as exc:
                        print(f'Status message cleanup failed: {exc}')
        db.push_to_db(SESSION, message, answer)
        sys.stdout.flush()

@BOT.message_handler(func=lambda message: True)
async def echo_message(message):
    ''' user text logic '''
    if message.chat.id > 0:
        answer = finder(message.from_user.username, message.text)
        await BOT.reply_to(message, answer.decode('utf-8','ignore'))
        db.push_to_db(SESSION, message)

async def listener(messages):
    ''' service method for telebot class '''
    for msg in messages:
        print(str(msg))
BOT.set_update_listener(listener)

BOT_COMMANDS = [
    BotCommand('start', 'Start the bot'),
    BotCommand('help', 'Show help'),
    BotCommand('face', 'Get a fake face'),
    BotCommand('talk', 'Get a random fortune'),
    BotCommand('insta', 'Generate an image with text'),
    BotCommand('instavideo', 'Generate a video with text'),
    BotCommand('stats', 'Show bot stats'),
    BotCommand('stop', 'Stop the bot'),
]

# Scoped command lists override the default list in real chats, so every
# scope must be updated too (older deployments left stale scoped lists).
BOT_COMMAND_SCOPES = [
    BotCommandScopeDefault(),
    BotCommandScopeAllPrivateChats(),
    BotCommandScopeAllGroupChats(),
    BotCommandScopeAllChatAdministrators(),
]


async def main():
    ''' register bot menu commands and start polling '''
    for scope in BOT_COMMAND_SCOPES:
        try:
            await BOT.set_my_commands(BOT_COMMANDS, scope=scope)
        except Exception:
            logger.exception(
                'Failed to set bot commands menu for %s',
                type(scope).__name__)
    await BOT.polling()


asyncio.run(main())
