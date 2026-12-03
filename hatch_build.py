'Builds the web app for the wheel: npm ci && npm run build in app/.'
import os, shutil, subprocess
from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class AppBuild(BuildHookInterface):
  def initialize(self, version, build_data):
    if version == 'editable': return  # runs from the tree: build app/dist yourself
    if not shutil.which('npm'): raise SystemExit("jmpdsk's web app needs Node.js and npm to build")
    app = os.path.join(self.root, 'app')
    for cmd in ['ci'], ['run', 'build']: subprocess.run(['npm', *cmd], cwd = app, check = True)
    build_data['force_include'][os.path.join(app, 'dist')] = 'jmpdsk/app/dist'
