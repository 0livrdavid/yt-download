#!/usr/bin/env python3

import sys
import argparse
from rich import print as rprint
from . import __version__
from .cli import CLI, LEGACY_COMMANDS
from .config import Config
from .config_manager import ConfigManager
from .url_validator import URLValidator
from .downloader import YTDownloader
from .updater import GitHubUpdater
from .engine import EngineManager, compatibility_hint
from .moises import offer_import
from .panels import UpdateMonitor, show_system, show_moises

INTERACTIVE_COMMANDS = [
    "/config         Configurações",
    "/history        Histórico de downloads",
    "/stats          Estatísticas",
    "/moises         Gerenciar Moises Play",
    "/system         Sistema e atualizações",
    "/clear          Limpar histórico",
    "/quit           Sair",
]

def create_parser():
    parser = argparse.ArgumentParser(
        description="Download YouTube videos and playlists as MP3 files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  yt-download                          # Interactive mode
  yt-download --url "youtube_url"      # Quick download with default settings
  yt-download --history                # Show download history
  yt-download --stats                  # Show download statistics
  yt-download --reset                  # Clear download history
  yt-download --config                 # Configure application settings
  yt-download --check                  # Check system requirements
  yt-download --update                 # Check for updates and install
        """
    )
    
    parser.add_argument('--url', '-u', type=str, help='YouTube URL to download')
    parser.add_argument('--format', '-f', choices=['mp3', 'm4a', 'ogg', 'wav'], 
                       default=None, help='Audio format (default: from config)')
    parser.add_argument('--quality', '-q', type=str, default=None,
                       help='Audio quality (default: from config)')
    parser.add_argument('--auto', '-a', action='store_true',
                       help='Auto mode: use best quality MP3')
    parser.add_argument('--history', action='store_true',
                       help='Show download history')
    parser.add_argument('--stats', action='store_true',
                       help='Show download statistics')
    parser.add_argument('--reset', '--clear', action='store_true',
                       help='Reset (clear) download history')
    parser.add_argument('--config', action='store_true',
                       help='Configure application settings')
    parser.add_argument('--system', action='store_true', help='System diagnostics and updates')
    parser.add_argument('--moises', action='store_true', help='Manage Moises Play')
    parser.add_argument('--check', action='store_true',
                       help='Check system requirements')
    parser.add_argument('--update', action='store_true',
                       help='Check for updates and install if available')
    parser.add_argument('--update-engine', action='store_true',
                       help='Update yt-dlp and EJS with confirmation')
    parser.add_argument('--version', '-v', action='version', version=__version__)
    
    return parser

def handle_download(cli, config, url, format_type=None, quality=None, auto_mode=False):
    # Usar configuração padrão se não especificado
    if format_type is None:
        format_type = config.get('audio_format', 'mp3')
    if quality is None:
        quality = config.get('audio_quality', '320')
    try:
        # Inicializar downloader com configuração
        downloader = YTDownloader(progress_callback=cli.show_progress, config=config.settings)
        
        # Verificar requisitos do sistema
        cli.show_progress("Verificando sistema...")
        system_check = downloader.check_system_requirements(
            check_network=False, check_updates=cli.updates is None)
        
        if not system_check['all_ok']:
            if not system_check['ffmpeg']['installed']:
                cli.show_error(f"FFmpeg: {system_check['ffmpeg']['error']}")
                rprint(f"[yellow]💡 {system_check['ffmpeg']['suggestion']}[/yellow]")
                return False
        if not system_check['engine']['ready']:
            cli.show_error('Motor YouTube incompleto. Resolva os avisos acima antes de baixar.')
            return False
        # Validar URL
        cli.show_progress("Validando URL...")
        url_info = URLValidator.validate_and_classify(url)
        
        if not url_info['valid']:
            cli.show_error(url_info['error'])
            return False
        
        # Usar URL limpa
        url = url_info['url']
        cli.show_url_info(url_info)
        
        # Se não for modo automático, perguntar configurações
        if not auto_mode:
            mode = cli.get_mode_choice(config.settings)
            if mode == "manual":
                format_type = cli.get_format_choice()
                quality = cli.get_quality_choice(format_type)
        else:
            mode = "auto"
        
        # Mostrar informações do download
        cli.show_download_start(mode, format_type, quality)
        
        # Realizar download
        result = downloader.download(
            url=url,
            format_type=format_type,
            quality=quality,
            is_playlist=url_info['is_playlist']
        )
        
        # Mostrar resultado
        if result['type'] == 'playlist':
            successful = result['successful']
            total = result['total']
            rprint(f"\n[green]✅ Playlist '{result['title']}' processada![/green]")
            rprint(f"[cyan]Downloads bem-sucedidos: {successful}/{total}[/cyan]")
            
            if result['results']:
                failed = [r for r in result['results'] if r['status'] == 'failed']
                if failed:
                    rprint(f"\n[yellow]⚠️  Falhas ({len(failed)}):[/yellow]")
                    for fail in failed[:5]:  # Mostrar apenas os primeiros 5
                        rprint(f"  • {fail['title']}")
        else:
            cli.show_success(result['title'], result['filename'], result.get('file_size'))

        offer_import(cli, config, result)
        return True
        
    except KeyboardInterrupt:
        rprint("\n[yellow]⚠️  Download cancelado pelo usuário[/yellow]")
        return False
    except Exception as e:
        cli.show_error(str(e))
        hint = compatibility_hint(e)
        if hint:
            cli.show_warning(hint)
        return False

def interactive_mode():
    cli = CLI()
    config = Config()
    
    if sys.stdin.isatty():
        cli.updates = UpdateMonitor()
        cli.updates.start()
    cli.show_welcome(config.settings)

    try:
        while True:
            try:
                # Obter URL
                user_input = cli.get_url_input(INTERACTIVE_COMMANDS)

                url = user_input["value"] if isinstance(user_input, dict) else user_input.strip()
                if not url:
                    cli.show_error("URL não pode estar vazia")
                    continue

                if url.startswith("/"):
                    if handle_interactive_command(cli, config, url):
                        break
                    config = Config()
                    cli.current_config = config.settings
                    continue

                # Processar download
                success = handle_download(cli, config, url)
                
                if success:
                    # Perguntar se quer continuar
                    if not cli.confirm_continue():
                        break
                else:
                    # Em caso de erro, perguntar se quer tentar novamente
                    if not cli.confirm_continue():
                        break
                        
            except KeyboardInterrupt:
                rprint("\n[yellow]👋 Até logo![/yellow]")
                break
            except Exception as e:
                cli.show_error(f"Erro inesperado: {str(e)}")
                if not cli.confirm_continue():
                    break
                    
    except KeyboardInterrupt:
        rprint("\n[yellow]👋 Até logo![/yellow]")

def handle_interactive_command(cli, config, command: str) -> bool:
    normalized = command.lower()

    if normalized in {"/quit", "/exit"}:
        return True

    if normalized == "/system":
        show_system(cli)
        return False

    if normalized == "/moises":
        show_moises(cli, config)
        return False

    if normalized in {"/", "/help"}:
        cli.show_command_help(INTERACTIVE_COMMANDS + LEGACY_COMMANDS)
        cli.wait_for_return()
        return False

    if normalized == "/config":
        ConfigManager().interactive_config(cli)
        return False

    downloader = YTDownloader(config=config.settings)

    if normalized == "/history":
        cli.show_history(downloader.get_history())
        cli.wait_for_return()
        return False

    if normalized == "/stats":
        cli.show_stats(downloader.get_stats())
        cli.wait_for_return()
        return False

    if normalized == "/check":
        system_check = downloader.check_system_requirements()
        rprint("\n[bold blue]🔍 Verificação do Sistema[/bold blue]\n")
        if system_check['ffmpeg']['installed']:
            rprint(f"[green]✅ FFmpeg: {system_check['ffmpeg']['version']} - OK[/green]")
        else:
            rprint(f"[red]❌ FFmpeg: {system_check['ffmpeg']['error']}[/red]")
            rprint(f"[yellow]💡 {system_check['ffmpeg']['suggestion']}[/yellow]")

        rprint(f"Motor: yt-dlp {system_check['engine']['version']} | EJS: {system_check['engine']['ejs_version'] or 'ausente'} | Runtime: {system_check['engine']['runtime'] or 'ausente'}")
        youtube_info = system_check['youtube']
        if youtube_info['all_working']:
            rprint(f"[green]✅ YouTube: {youtube_info['overall_status'].title()}[/green]")
        else:
            rprint(f"[red]❌ YouTube: {youtube_info['overall_status'].title()}[/red]")
        cli.wait_for_return()
        return False

    if normalized == "/update-engine":
        if EngineManager().interactive_update() and cli.updates:
            cli.updates.installed.add("engine")
        cli.wait_for_return()
        return False

    if normalized == "/update":
        updater = GitHubUpdater()
        updater.interactive_update()
        if updater.installed and cli.updates:
            cli.updates.installed.add("app")
        cli.wait_for_return()
        return False

    if normalized in {"/clear", "/reset"}:
        if cli.show_reset_confirmation():
            downloader.reset_history()
            cli.show_reset_success()
        else:
            rprint("\n[yellow]Operação cancelada[/yellow]")
        cli.wait_for_return()
        return False

    cli.show_warning(f"Comando não reconhecido: {command}")
    cli.wait_for_return()
    return False

def main():
    try:
        parser = create_parser()
        args = parser.parse_args()
        
        cli = CLI()
        config = Config()
        if args.system:
            show_system(cli)
            return
        if args.moises:
            show_moises(cli, config)
            return
        downloader = YTDownloader()
        
        # Mostrar histórico
        if args.history:
            history = downloader.get_history()
            cli.show_history(history)
            return
        
        # Mostrar estatísticas
        if args.stats:
            stats = downloader.get_stats()
            cli.show_stats(stats)
            return
        
        # Reset do histórico
        if args.reset:
            if cli.show_reset_confirmation():
                downloader.reset_history()
                cli.show_reset_success()
            else:
                rprint("\n[yellow]Operação cancelada[/yellow]")
            return
        
        # Configuração
        if args.config:
            config_manager = ConfigManager()
            config_manager.interactive_config()
            return
        
        # Verificação do sistema
        if args.check:
            system_check = downloader.check_system_requirements()
            
            rprint("\n[bold blue]🔍 Verificação do Sistema[/bold blue]\n")
            
            # FFmpeg
            if system_check['ffmpeg']['installed']:
                rprint(f"[green]✅ FFmpeg: {system_check['ffmpeg']['version']} - OK[/green]")
            else:
                rprint(f"[red]❌ FFmpeg: {system_check['ffmpeg']['error']}[/red]")
                rprint(f"[yellow]💡 {system_check['ffmpeg']['suggestion']}[/yellow]")
            
            # YouTube
            rprint(f"Motor: yt-dlp {system_check['engine']['version']} | EJS: {system_check['engine']['ejs_version'] or 'ausente'} | Runtime: {system_check['engine']['runtime'] or 'ausente'}")
            youtube_info = system_check['youtube']
            if youtube_info['all_working']:
                rprint(f"[green]✅ YouTube: {youtube_info['overall_status'].title()}[/green]")
                # Mostrar latências dos endpoints
                for endpoint, data in youtube_info['endpoints'].items():
                    if data['status'] == 'online':
                        endpoint_name = endpoint.split('//')[1].split('.')[0]
                        rprint(f"  [dim]• {endpoint_name}: {data['response_time']}ms[/dim]")
            else:
                rprint(f"[red]❌ YouTube: {youtube_info['overall_status'].title()}[/red]")
                # Mostrar quais endpoints falharam
                for endpoint, data in youtube_info['endpoints'].items():
                    if data['status'] == 'offline':
                        endpoint_name = endpoint.split('//')[1].split('.')[0]
                        rprint(f"  [dim]• {endpoint_name}: offline[/dim]")
            
            # Status geral
            if system_check['all_ok']:
                rprint("\n[green]🎉 Sistema pronto para uso![/green]")
            else:
                rprint("\n[red]⚠️  Resolva os problemas acima antes de usar[/red]")
            
            return
        
        if args.update_engine:
            success = EngineManager().interactive_update()
            sys.exit(0 if success else 1)

        # Update
        if args.update:
            updater = GitHubUpdater()
            updater.interactive_update()
            return
        
        # Download direto via argumentos
        if args.url:
            format_type = args.format
            quality = args.quality
            # Se formato ou qualidade foram especificados, usar modo automático
            auto_mode = args.auto or args.format is not None or args.quality is not None
            
            success = handle_download(cli, config, args.url, format_type, quality, auto_mode)
            sys.exit(0 if success else 1)
        
        # Modo interativo
        interactive_mode()
        
    except KeyboardInterrupt:
        rprint("\n[yellow]👋 Até logo![/yellow]")
        sys.exit(0)
    except Exception as e:
        rprint(f"\n[red]❌ Erro fatal: {str(e)}[/red]")
        sys.exit(1)

if __name__ == "__main__":
    main()
