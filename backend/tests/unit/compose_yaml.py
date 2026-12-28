"""Read individual Compose files for static checks, without global YAML changes."""
import yaml


class _ComposeLoader(yaml.SafeLoader):
    pass


def _reset(loader, node):
    # The server overlay only resets empty lists. Reject other shapes.
    if not isinstance(node, yaml.SequenceNode) or node.value:
        raise yaml.constructor.ConstructorError(None, None, "expected !reset []", node.start_mark)
    return []


_ComposeLoader.add_constructor("!reset", _reset)
_ComposeLoader.add_constructor("!override", yaml.SafeLoader.construct_sequence)


def load_compose(text):
    return yaml.load(text, Loader=_ComposeLoader)
