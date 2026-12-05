from ... import check
from ... import lang
from .. import asdl


def test_asdl():
    asdl_src = lang.get_relative_resources(globals=globals())['mini-python.asdl'].read_bytes().decode('utf-8')
    flat_nodes = asdl.flatten(asdl.AsdlParser().parse(asdl_src))
    node_fields = asdl.build_fields_info(flat_nodes)
    assert node_fields == {
        'BinOp': {
            'col_offset': ('int', 1),
            'end_col_offset': ('int', '?'),
            'end_lineno': ('int', '?'),
            'left': ('expr', 1),
            'lineno': ('int', 1),
            'op': ('operator', 1),
            'right': ('expr', 1),
        },
        'BoolOp': {
            'col_offset': ('int', 1),
            'end_col_offset': ('int', '?'),
            'end_lineno': ('int', '?'),
            'lineno': ('int', 1),
            'op': ('boolop', 1),
            'values': ('expr', '*'),
        },
        'Constant': {
            'col_offset': ('int', 1),
            'end_col_offset': ('int', '?'),
            'end_lineno': ('int', '?'),
            'kind': ('string', '?'),
            'lineno': ('int', 1),
            'value': ('constant', 1),
        },
        'UnaryOp': {
            'col_offset': ('int', 1),
            'end_col_offset': ('int', '?'),
            'end_lineno': ('int', '?'),
            'lineno': ('int', 1),
            'op': ('unaryop', 1),
            'operand': ('expr', 1),
        },
        'expr': {
            'col_offset': ('int', 1),
            'end_col_offset': ('int', '?'),
            'end_lineno': ('int', '?'),
            'lineno': ('int', 1),
        },
    }


def test_asdl_quantifiers_and_repr():
    src = """
    module Test
    {
        expr = Dict(expr?* keys, expr* values)
             | OptSeq(expr*? items)
             | Constant(constant value, string? kind)
             | Bare(int, int*, string?)
             attributes (int lineno, int col_offset, int? end_lineno, int? end_col_offset)

        alias = (identifier name, identifier? asname)
                attributes (int lineno, int col_offset, int? end_lineno, int? end_col_offset)
    }
    """
    mod = asdl.AsdlParser().parse(src)

    expr = mod.types['expr']
    assert isinstance(expr, asdl.Sum)
    ctors = {c.name: c for c in expr.types}

    dict_keys, dict_values = check.not_none(ctors['Dict'].fields)
    assert dict_keys.quantifiers == (asdl.Quantifier.OPTIONAL, asdl.Quantifier.SEQUENCE)
    assert dict_keys.seq is True
    assert dict_keys.opt is False
    assert str(dict_keys) == 'expr?* keys'
    assert repr(dict_keys) == 'Field(expr, keys, quantifiers=[OPTIONAL, SEQUENCE])'

    assert dict_values.quantifiers == (asdl.Quantifier.SEQUENCE,)
    assert dict_values.seq is True
    assert dict_values.opt is False
    assert str(dict_values) == 'expr* values'
    assert repr(dict_values) == 'Field(expr, values, quantifiers=[SEQUENCE])'

    (opt_seq_items,) = check.not_none(ctors['OptSeq'].fields)
    assert opt_seq_items.quantifiers == (asdl.Quantifier.SEQUENCE, asdl.Quantifier.OPTIONAL)
    assert opt_seq_items.seq is False
    assert opt_seq_items.opt is True
    assert str(opt_seq_items) == 'expr*? items'
    assert repr(opt_seq_items) == 'Field(expr, items, quantifiers=[SEQUENCE, OPTIONAL])'

    bare_plain, bare_seq, bare_opt = check.not_none(ctors['Bare'].fields)
    assert bare_plain.quantifiers == ()
    assert bare_plain.seq is False
    assert bare_plain.opt is False
    assert repr(bare_plain) == 'Field(int)'
    assert repr(bare_seq) == 'Field(int, quantifiers=[SEQUENCE])'
    assert repr(bare_opt) == 'Field(string, quantifiers=[OPTIONAL])'

    assert expr.attributes is not None
    assert repr(expr.attributes[0]) == 'Field(int, lineno)'
    assert repr(expr.attributes[1]) == 'Field(int, col_offset)'
    assert repr(expr.attributes[2]) == 'Field(int, end_lineno, quantifiers=[OPTIONAL])'
    assert repr(expr.attributes[3]) == 'Field(int, end_col_offset, quantifiers=[OPTIONAL])'

    alias = mod.types['alias']
    assert str(alias) == (
        'Product([Field(identifier, name), Field(identifier, asname, quantifiers=[OPTIONAL])], '
        '[Field(int, lineno), Field(int, col_offset), '
        'Field(int, end_lineno, quantifiers=[OPTIONAL]), Field(int, end_col_offset, quantifiers=[OPTIONAL])])'
    )

    flat_nodes = asdl.flatten(asdl.AsdlParser().parse("""
    module DictOnly
    {
        expr = Dict(expr?* keys, expr* values)
    }
    """))
    assert asdl.build_fields_info(flat_nodes) == {
        'Dict': {
            'keys': ('expr', '*'),
            'values': ('expr', '*'),
        },
    }
