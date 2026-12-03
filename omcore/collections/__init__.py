# fmt: off
# ruff: noqa: I001
# @om-recommended-import-alias "col"
from .. import lang as _lang


with _lang.auto_proxy_init(
        globals(),
        update_exports=True,
):
    ##

    from .attrregistry import (  # noqa
        AttrRegistry,

        AttrRegistryCache,
        StrongAttrRegistryCache,
        WeakAttrRegistryCache,
    )

    from .bimap import (  # noqa
        BiMap,

        make_bi_map,

        MutableBiMap,

        make_mutable_bi_map,
    )

    from .btreemap.btreemap import (  # noqa
        BtreeMap,
        new_btree_map,
    )

    from .btreeseq.btreeseq import (  # noqa
        BtreeSeq,
        new_btree_seq,
    )

    from . import cache  # noqa

    from . import coerce  # noqa

    from .coerce import (  # noqa
        seq,
        opt_seq,
        seq_or_none,
        seq_of,
        opt_seq_of,
        seq_of_or_none,

        tuple_of,
        opt_tuple_of,

        abs_set,
        opt_abs_set,
        abs_set_of,
        opt_abs_set_of,
        abs_set_or_none,
        abs_set_of_or_none,

        frozenset_,
        opt_frozenset,
        frozenset_of,
        opt_frozenset_of,
        frozenset_or_none,
        frozenset_of_or_none,

        map,  # noqa
        opt_map,
        map_of,
        opt_map_of,
        map_or_none,
        map_of_or_none,
    )

    from .frozen import (  # noqa
        Frozen,
        FrozenDict,
        FrozenList,
        frozendict,  # noqa
        frozenlist,
    )

    from .hamt.hamtmap import (  # noqa
        HamtMap,
        new_hamt_map,
        is_hamt_available,
    )

    from .hasheq import (  # noqa
        HashEq,
        HashEqMap,
        HashEq_,
        hash_eq,
    )

    from .identity import (  # noqa
        IdentityKeyDict,
        IdentitySet,
        IdentityWeakKeyDictionary,
        IdentityWeakSet,
    )

    from .impls import (  # noqa
        new_persistent_seq,

        new_persistent_map,

        new_sorted_map,
        new_sorted_mutable_map,

        new_persistent_sorted_map,
    )

    from .iterators import (  # noqa
        HasNextIterator,
    )

    from . import kv  # noqa

    from .linkedlist import (  # noqa
        BaseLinkedList,

        NodeLinkedList,

        OpenLinkedList,
    )

    from .mappings import (  # noqa
        multikey_dict,

        guarded_map_update,

        map_contains,

        MissingDict,

        DictFactory,
        dict_factory,

        IterValuesView,
        IterValuesViewMapping,
        IterItemsView,
        IterItemsViewMapping,
    )

    from .multimaps import (  # noqa
        MultiMap,

        SequenceMultiMap,
        AbstractSetMultiMap,

        BiMultiMap,
        InverseBiMultiMap,

        SequenceBiMultiMap,
        AbstractSetBiMultiMap,

        TupleBiMultiMap,
        seq_bi_multi_map,

        FrozensetBiMultiMap,
        abs_set_bi_multi_map,
    )

    from .ordered import (  # noqa
        OrderedFrozenSet,
        OrderedSet,
    )

    from .persistent import (  # noqa
        PersistentSequence,

        PersistentMap,
        PersistentMapping,
    )

    from .persistentsorted import (  # noqa
        PersistentSortedMapping,
    )

    from .proxy import (  # noqa
        Proxy,
        ProxyMapping,
        ProxySequence,
        ProxySet,
    )

    from .ranked import (  # noqa
        RankedSeq,
        RankedSetSeq,
    )

    from .skiplist import (  # noqa
        SkipList,
        SkipListDict,
    )

    from .sorted import (  # noqa
        BisectSortedMapping,
        SortedCollection,
        SortedItems,
        SortedIter,
        SortedListDict,
        SortedMapping,
        SortedMutableMapping,
    )

    from .treap.treapmap import (  # noqa
        TreapMap,
        new_treap_map,
    )

    from .trie import (  # noqa
        Trie,
    )

    from .unmodifiable import (  # noqa
        Unmodifiable,
        UnmodifiableMapping,
        UnmodifiableSequence,
        UnmodifiableSet,
    )

    from .utils import (  # noqa
        PartitionResult,
        make_map,
        make_map_by,
        map_keys,
        map_values,
        multi_map,
        multi_map_by,
        partition,
        unique,
    )

    #

    from ..lite.typemaps import (  # noqa
        TypeMap,

        DynamicTypeMap,
    )
