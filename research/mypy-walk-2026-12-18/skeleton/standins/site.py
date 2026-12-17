# probe stand-in: throwing stub, not an implementation

ENABLE_USER_SITE: bool = False

USER_BASE: str = '/root/.local'

USER_SITE: str = '/root/.local/lib/python3.13/site-packages'

def _get_implementation(*args, **kwargs):
    raise NotImplementedError('site._get_implementation')

def _get_path(*args, **kwargs):
    raise NotImplementedError('site._get_path')

def _getuserbase(*args, **kwargs):
    raise NotImplementedError('site._getuserbase')

def _init_pathinfo(*args, **kwargs):
    raise NotImplementedError('site._init_pathinfo')

def _script(*args, **kwargs):
    raise NotImplementedError('site._script')

def _trace(*args, **kwargs):
    raise NotImplementedError('site._trace')

def abs_paths(*args, **kwargs):
    raise NotImplementedError('site.abs_paths')

def addpackage(*args, **kwargs):
    raise NotImplementedError('site.addpackage')

def addsitedir(*args, **kwargs):
    raise NotImplementedError('site.addsitedir')

def addsitepackages(*args, **kwargs):
    raise NotImplementedError('site.addsitepackages')

def addusersitepackages(*args, **kwargs):
    raise NotImplementedError('site.addusersitepackages')

def check_enableusersite(*args, **kwargs):
    raise NotImplementedError('site.check_enableusersite')

def enablerlcompleter(*args, **kwargs):
    raise NotImplementedError('site.enablerlcompleter')

def execsitecustomize(*args, **kwargs):
    raise NotImplementedError('site.execsitecustomize')

def execusercustomize(*args, **kwargs):
    raise NotImplementedError('site.execusercustomize')

def gethistoryfile(*args, **kwargs):
    raise NotImplementedError('site.gethistoryfile')

def getsitepackages(*args, **kwargs):
    raise NotImplementedError('site.getsitepackages')

def getuserbase(*args, **kwargs):
    raise NotImplementedError('site.getuserbase')

def getusersitepackages(*args, **kwargs):
    raise NotImplementedError('site.getusersitepackages')

def main(*args, **kwargs):
    raise NotImplementedError('site.main')

def makepath(*args, **kwargs):
    raise NotImplementedError('site.makepath')

def register_readline(*args, **kwargs):
    raise NotImplementedError('site.register_readline')

def removeduppaths(*args, **kwargs):
    raise NotImplementedError('site.removeduppaths')

def setcopyright(*args, **kwargs):
    raise NotImplementedError('site.setcopyright')

def sethelper(*args, **kwargs):
    raise NotImplementedError('site.sethelper')

def setquit(*args, **kwargs):
    raise NotImplementedError('site.setquit')

def venv(*args, **kwargs):
    raise NotImplementedError('site.venv')
