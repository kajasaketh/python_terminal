import os
import sys
import shlex
import shutil
import subprocess
import argparse
import traceback
from functools import wraps


try:
    import psutil
except Exception:
    psutil = None


try:
    import readline
except Exception:
    readline = None



from flask import Flask, request, jsonify, send_from_directory



PROMPT = "kaja> "



def safe_path(path: str) -> str:
    """Return an absolute normalized path. (No chroot enforced here.)"""
    return os.path.abspath(os.path.expanduser(path))


def capture_output(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            return f"Error: {e}\n" + traceback.format_exc()
    return wrapper


@capture_output
def cmd_pwd(args):
    return os.getcwd() + "\n"

@capture_output
def cmd_ls(args):
    path = args[0] if args else '.'
    path = safe_path(path)
    if not os.path.exists(path):
        return f"ls: cannot access '{path}': No such file or directory\n"
    if os.path.isdir(path):
        items = os.listdir(path)
        return "\n".join(items) + ("\n" if items else "\n")
    else:
        return os.path.basename(path) + "\n"

@capture_output
def cmd_cd(args):
    if not args:
        target = os.path.expanduser('~')
    else:
        target = args[0]
    target = safe_path(target)
    os.chdir(target)
    return ""

@capture_output
def cmd_mkdir(args):
    if not args:
        return "mkdir: missing operand\n"
    for p in args:
        os.makedirs(safe_path(p), exist_ok=True)
    return ""

@capture_output
def cmd_rm(args):
    if not args:
        return "rm: missing operand\n"
    out = []
    for p in args:
        pth = safe_path(p)
        if os.path.isdir(pth):
            try:
                shutil.rmtree(pth)
                out.append("")
            except Exception as e:
                out.append(f"rm: failed to remove '{p}': {e}")
        elif os.path.exists(pth):
            os.remove(pth)
        else:
            out.append(f"rm: cannot remove '{p}': No such file or directory")
    return "\n".join([o for o in out if o]) + ("\n" if any(out) else "")

@capture_output
def cmd_touch(args):
    if not args:
        return "touch: missing file operand\n"
    for p in args:
        pth = safe_path(p)
        open(pth, 'a').close()
    return ""

@capture_output
def cmd_cat(args):
    if not args:
        return "cat: missing file operand\n"
    out = []
    for p in args:
        pth = safe_path(p)
        if not os.path.exists(pth):
            out.append(f"cat: {p}: No such file or directory")
        elif os.path.isdir(pth):
            out.append(f"cat: {p}: Is a directory")
        else:
            with open(pth, 'r', errors='replace') as f:
                out.append(f.read())
    return "\n".join(out)

@capture_output
def cmd_mv(args):
    if len(args) < 2:
        return "mv: missing file operand\n"
    srcs = args[:-1]
    dest = safe_path(args[-1])
    if len(srcs) > 1 and not os.path.isdir(dest):
        return "mv: target is not a directory\n"
    for s in srcs:
        sabs = safe_path(s)
        shutil.move(sabs, dest)
    return ""

@capture_output
def cmd_cp(args):
    if len(args) < 2:
        return "cp: missing file operand\n"
    srcs = args[:-1]
    dest = safe_path(args[-1])
    if len(srcs) > 1 and not os.path.isdir(dest):
        return "cp: target is not a directory\n"
    for s in srcs:
        sabs = safe_path(s)
        if os.path.isdir(sabs):
            shutil.copytree(sabs, os.path.join(dest, os.path.basename(sabs)))
        else:
            shutil.copy2(sabs, dest)
    return ""

@capture_output
def cmd_echo(args):
    return " ".join(args) + "\n"

@capture_output
def cmd_help(args):
    names = sorted(COMMANDS.keys())
    return "Available commands: " + ", ".join(names) + "\n"

@capture_output
def cmd_ps(args):
    if psutil:
        procs = []
        for p in psutil.process_iter(['pid', 'name', 'username', 'cpu_percent', 'memory_percent']):
            procs.append(f"{p.info['pid']:6} {p.info['name'][:20]:20} {p.info.get('username','')[:15]:15} CPU:{p.info.get('cpu_percent',0):5} MEM:{p.info.get('memory_percent',0):5}")
        return "\n".join(procs) + "\n"
    else:
      
        if os.name == 'nt':
            out = subprocess.check_output(['tasklist'], shell=False, stderr=subprocess.STDOUT)
            return out.decode(errors='replace')
        else:
            out = subprocess.check_output(['ps', 'aux'], stderr=subprocess.STDOUT)
            return out.decode(errors='replace')

@capture_output
def cmd_monitor(args):
    """Returns a short CPU/memory summary. Requires psutil for nicer output."""
    if not psutil:
        return "monitor: psutil not installed. Install with `pip install psutil` for richer output.\n"
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    top = []
    for p in sorted(psutil.process_iter(['pid','name','memory_percent']), key=lambda x: x.info.get('memory_percent') or 0, reverse=True)[:5]:
        info = p.info
        top.append(f"{info.get('pid',0):6} {info.get('name','')[:20]:20} MEM%:{info.get('memory_percent',0):5.1f}")
    s = f"CPU: {cpu}%\nMemory: {mem.percent}% ({mem.used//1024//1024}MB / {mem.total//1024//1024}MB)\nTop memory processes:\n"
    s += "\n".join(top) + "\n"
    return s

@capture_output
def cmd_exec(args):
    """Execute arbitrary shell command (a little less safe) and return output."""
    if not args:
        return "exec: missing command\n"
    try:
        out = subprocess.check_output(args, stderr=subprocess.STDOUT, shell=False)
        return out.decode(errors='replace')
    except subprocess.CalledProcessError as e:
        return e.output.decode(errors='replace') + f"\nExit status: {e.returncode}\n"

@capture_output
def cmd_exit(args):
    raise SystemExit(0)




COMMANDS = {
    'pwd': cmd_pwd,
    'ls': cmd_ls,
    'cd': cmd_cd,
    'mkdir': cmd_mkdir,
    'rm': cmd_rm,
    'touch': cmd_touch,
    'cat': cmd_cat,
    'mv': cmd_mv,
    'cp': cmd_cp,
    'echo': cmd_echo,
    'help': cmd_help,
    'ps': cmd_ps,
    'monitor': cmd_monitor,
    'exec': cmd_exec,  
    'exit': cmd_exit,
    'quit': cmd_exit,
}


def nl_to_cmd(nl: str) -> str:
    """Naive natural language translator for simple commands."""
    s = nl.lower().strip()
    tokens = s.split()

    
    if s.startswith('create folder') or s.startswith('make folder') or 'create a folder' in s:
        name = tokens[-1]
        return f"mkdir {shlex.quote(name)}"

  
    if 'delete folder' in s or 'remove folder' in s:
        name = tokens[-1]
        return f"rmdir /s /q {shlex.quote(name)}"  # Windows recursive delete folder

    if s.startswith('delete file') or s.startswith('remove file'):
        name = tokens[-1]
        return f"del {shlex.quote(name)}"

    if s.startswith('create file') or s.startswith('touch file') or 'make file' in s:
        name = tokens[-1]
        return f"echo. > {shlex.quote(name)}"

  
    if s.startswith('move') and ' to ' in s:
        parts = s.split(' to ')
        left = parts[0].replace('move', '').strip()
        right = parts[1].strip()
        return f"move {shlex.quote(left)} {shlex.quote(right)}"

  
    if s.startswith('copy') and ' to ' in s:
        parts = s.split(' to ')
        left = parts[0].replace('copy', '').strip()
        right = parts[1].strip()
        return f"copy {shlex.quote(left)} {shlex.quote(right)}"

   
    if s.startswith('rename file') and ' to ' in s:
        parts = s.split(' to ')
        left = parts[0].replace('rename file', '').strip()
        right = parts[1].strip()
        return f"rename {shlex.quote(left)} {shlex.quote(right)}"

    
    if s.startswith('go to folder') or s.startswith('change directory to'):
        name = tokens[-1]
        return f"cd {shlex.quote(name)}"

    if s.startswith('show current directory') or s.startswith('current folder'):
        return "pwd"

    
    if s.startswith('list files') or s.startswith('show files') or 'all files' in s:
        return "dir"

    if s.startswith('show file') or s.startswith('display file'):
        name = tokens[-1]
        return f"type {shlex.quote(name)}"

    
    if s.startswith('show processes') or 'list processes' in s:
        return "tasklist"

    if s.startswith('kill process') or s.startswith('terminate process'):
        
        name = tokens[-1]
        return f"taskkill /f /im {shlex.quote(name)}"

    if s.startswith('say') or s.startswith('echo'):
        msg = " ".join(tokens[1:])
        return f"echo {msg}"

   
    return s



def setup_readline():
    if not readline:
        return
    try:
        readline.parse_and_bind('tab: complete')
    except Exception:
        pass
    def completer(text, state):
        options = [c for c in COMMANDS.keys() if c.startswith(text)]
        if state < len(options):
            return options[state] + ' '
        return None
    try:
        readline.set_completer(completer)
    except Exception:
        pass


def run_command_line(cmdline: str) -> str:
    cmdline = cmdline.strip()
    if not cmdline:
        return ""

    #
    if cmdline.startswith('nl:'):
        cmdline = nl_to_cmd(cmdline[3:].strip())
       
        cmdline = cmdline.replace('"', '').replace("'", "").strip()
        print(f"[DEBUG] Translated NL to command: {cmdline}")
    

  
    try:
        parts = shlex.split(cmdline)
    except Exception:
        parts = cmdline.split()

    if not parts:
        return ""

    cmd = parts[0]
    args = parts[1:]

    f = COMMANDS.get(cmd)
    if f:
        return f(args)

    
    try:
        return cmd_exec([cmd] + args)
    except FileNotFoundError:
        return f"Unknown command: {cmd} (not found on this system)\n"
    except Exception as e:
        return f"Error executing command {cmd}: {e}\n"


def repl():
    setup_readline()
    try:
        while True:
            try:
                line = input(PROMPT)
            except EOFError:
                print()
                break
            except KeyboardInterrupt:
                print()
                continue
            out = run_command_line(line)
            if out:
                print(out, end='')
    except SystemExit:
        print('Goodbye.')



def create_flask_app():
    if not Flask:
        raise RuntimeError("Flask not installed. pip install flask")
    app = Flask(__name__, static_folder='frontend', static_url_path='')

    
    @app.route('/')
    def index():
        return send_from_directory(app.static_folder, 'index.html')

    
    @app.route('/terminal', methods=['POST'])
    def terminal_api():
        data = request.get_json(force=True)
        cmd = data.get('cmd', '')
        out = run_command_line(cmd)
        return jsonify({'output': out})

    return app

# ----------------- MAIN -----------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--web', action='store_true', help='Start web UI')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=5000)
    args = parser.parse_args()

    if args.web:
        app = create_flask_app()
        print(f"Starting web UI at http://{args.host}:{args.port}")
        app.run(host=args.host, port=args.port, debug=True)
    else:
        print("Starting Python CLI terminal (type 'help')")
        repl()

if __name__ == "__main__":
    main()
