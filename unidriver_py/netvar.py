import struct
from abc import ABCMeta, abstractmethod
from contextlib import suppress
from enum import Enum, IntEnum
from typing import Any, Dict, Generic, Iterator, List, NamedTuple, Type, TypeVar, Union

from irspy.utils import Timer  # type: ignore[import]

from unidriver_py.unidriver import UnidriverIO


class NetVarCTypes(str, Enum):
    U8 = 'u8'
    U16 = 'u16'
    U32 = 'u32'
    U64 = 'u64'
    I8 = 'i8'
    I16 = 'i16'
    I32 = 'i32'
    I64 = 'i64'
    F32 = 'f32'
    F64 = 'f64'
    BIT = 'bit'

    def __str__(self) -> str:
        return self.value


class NetVarModes(IntEnum):
    R = 0
    RW = 1


T = TypeVar('T', int, float, bool)


class NetVarType(Generic[T], NamedTuple):
    name: str
    size: int
    pytype_fabric: Type[T]
    ctype: NetVarCTypes
    format: str


_NetVarTypes = Union['NetVarType[int]', 'NetVarType[float]', 'NetVarType[bool]']
_types: Dict[NetVarCTypes, _NetVarTypes] = {
    NetVarCTypes.U8: NetVarType(
        name='u8', size=8, pytype_fabric=int, ctype=NetVarCTypes.U8, format='B'
    ),
    NetVarCTypes.U16: NetVarType(
        name='u16', size=16, pytype_fabric=int, ctype=NetVarCTypes.U16, format='H'
    ),
    NetVarCTypes.U32: NetVarType(
        name='u32', size=32, pytype_fabric=int, ctype=NetVarCTypes.U32, format='I'
    ),
    NetVarCTypes.U64: NetVarType(
        name='u64', size=64, pytype_fabric=int, ctype=NetVarCTypes.U64, format='Q'
    ),
    NetVarCTypes.I8: NetVarType(
        name='i8', size=8, pytype_fabric=int, ctype=NetVarCTypes.I8, format='b'
    ),
    NetVarCTypes.I16: NetVarType(
        name='i16', size=16, pytype_fabric=int, ctype=NetVarCTypes.I8, format='h'
    ),
    NetVarCTypes.I32: NetVarType(
        name='i32', size=32, pytype_fabric=int, ctype=NetVarCTypes.I16, format='i'
    ),
    NetVarCTypes.I64: NetVarType(
        name='i64', size=64, pytype_fabric=int, ctype=NetVarCTypes.I32, format='q'
    ),
    NetVarCTypes.F32: NetVarType(
        name='f32', size=32, pytype_fabric=float, ctype=NetVarCTypes.F32, format='f'
    ),
    NetVarCTypes.F64: NetVarType(
        name='f64', size=64, pytype_fabric=float, ctype=NetVarCTypes.F64, format='d'
    ),
    NetVarCTypes.BIT: NetVarType(
        name='bit', size=1, pytype_fabric=bool, ctype=NetVarCTypes.BIT, format=''
    ),
}


class NetVarIndex(NamedTuple):
    byte_index: int
    bit_index: Union[int, None] = None

    def __repr__(self) -> str:
        return f'{self.byte_index}' + (f'-{self.bit_index}' if self.bit_index is not None else '')


class NetVar(Generic[T], metaclass=ABCMeta):
    @abstractmethod
    def get(self) -> T:
        pass

    @abstractmethod
    def set(self, value: T) -> None:
        pass

    @abstractmethod
    def type(self) -> NetVarType:  # type: ignore[type-arg]
        pass

    @abstractmethod
    def index(self) -> NetVarIndex:
        pass

    @abstractmethod
    def set_index(self, index: NetVarIndex) -> None:
        pass

    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def mode(self) -> NetVarModes:
        pass


class SimpleNetVar(NetVar[T], Generic[T]):
    def __init__(
        self,
        unidriver: UnidriverIO,
        name: str,
        device_handle: int,
        type_: 'NetVarType[T]',
        index: NetVarIndex,
        mode: NetVarModes,
    ) -> None:
        assert type_.ctype != NetVarCTypes.BIT or (
            index.bit_index is not None and 0 <= index.bit_index < 8
        ), f'Invalid bit index for bit network variable, {index}, {type_.ctype.name}'
        self.__unidriver = unidriver
        self.__name = name
        self.__type: NetVarType[T] = type_
        self.__index = index
        self.__mode = mode
        self.__device_handle = device_handle

    def get(self) -> T:
        if self.__type.ctype == NetVarCTypes.BIT:
            assert self.__index.bit_index is not None
            val = self.__unidriver.read_bit(
                self.__device_handle, self.__index.byte_index, self.__index.bit_index
            )
        else:
            bytes_ = self.__unidriver.read_bytes(
                self.__device_handle, self.__index.byte_index, self.__type.size // 8
            )
            val = struct.unpack(self.__type.format, bytes_)[0]
        return self.__type.pytype_fabric(val)

    def set(self, value: T) -> None:
        assert self.__mode == NetVarModes.RW
        assert isinstance(value, self.__type.pytype_fabric)
        if self.__type.ctype == NetVarCTypes.BIT:
            if not self.__index.bit_index:
                return
            self.__unidriver.write_bit(
                self.__device_handle, self.__index.byte_index, self.__index.bit_index, bool(value)
            )
        else:
            _bytes = struct.pack(self.__type.format, value)
            self.__unidriver.write_bytes(self.__device_handle, self.__index.byte_index, _bytes)

    def type(self) -> 'NetVarType[T]':
        return self.__type

    def index(self) -> NetVarIndex:
        return self.__index

    def set_index(self, index: NetVarIndex) -> None:
        self.__index = index

    def name(self) -> str:
        return self.__name

    def mode(self) -> NetVarModes:
        return self.__mode


class BufferedNetVar(NetVar[T]):
    def __init__(self, simple_net_var: SimpleNetVar[T], delay: int) -> None:
        self.__delay = delay
        self.__buffer: Union[T, None] = None
        self.__timer = Timer(self.__delay)
        self.__simple_net_var: Union[SimpleNetVar[int], SimpleNetVar[float], SimpleNetVar[bool]] = (
            simple_net_var
        )

    def get(self) -> T:
        if self.__timer.check() or not self.__timer.started():
            return self.__simple_net_var.get()  # type: ignore[return-value]
        else:
            assert self.__buffer is not None
            return self.__buffer

    def set(self, value: T) -> None:
        self.__simple_net_var.set(value)  # type: ignore[arg-type]
        self.__buffer = value
        self.__timer.start()

    def type(self) -> NetVarType:  # type: ignore[type-arg]
        return self.__simple_net_var.type()

    def index(self) -> NetVarIndex:
        return self.__simple_net_var.index()

    def set_index(self, index: NetVarIndex) -> None:
        self.__simple_net_var.set_index(index)

    def name(self) -> str:
        return self.__simple_net_var.name()

    def mode(self) -> NetVarModes:
        return self.__simple_net_var.mode()


class NetVarFabric:
    def __init__(self, unidriver: UnidriverIO, device_handle: int) -> None:
        self.__unidriver = unidriver
        self.__device_handle = device_handle
        self.__last_var: Union[NetVar[Any], None] = None

    def make(
        self,
        name: str,
        type_code_: NetVarCTypes,
        index: Union[NetVarIndex, None, int] = None,
        mode: NetVarModes = NetVarModes.RW,
    ) -> Union[SimpleNetVar[int], SimpleNetVar[float], SimpleNetVar[bool]]:
        type_: _NetVarTypes = _types[type_code_]
        if index is None:
            index = calc_next_netvar_index(type_, self.__last_var)
        elif isinstance(index, int):
            index = NetVarIndex(index)
        net_var: SimpleNetVar[Any] = SimpleNetVar(
            self.__unidriver, name, self.__device_handle, type_, index, mode
        )
        self.__last_var = net_var
        return net_var


def calc_next_netvar_index(
    type_: NetVarType,  # type: ignore[type-arg]
    last_var: Union[NetVar[Any], None] = None,
) -> NetVarIndex:
    if last_var is None:
        return NetVarIndex(byte_index=0, bit_index=0 if type_.ctype == NetVarCTypes.BIT else None)

    is_last_bit = last_var.type().ctype == NetVarCTypes.BIT
    is_next_bit = type_.ctype == NetVarCTypes.BIT
    next_byte_index, next_bit_index = last_var.index()

    if is_last_bit and is_next_bit:
        assert next_bit_index is not None
        if next_bit_index >= 7:
            next_bit_index = 0
            next_byte_index += 1
        else:
            next_bit_index += 1
    elif is_last_bit and not is_next_bit:
        next_byte_index += 1
        next_bit_index = None
    elif not is_last_bit and is_next_bit:
        next_byte_index += last_var.type().size // 8
        next_bit_index = 0
    elif not is_last_bit and not is_next_bit:
        assert next_bit_index is None
        next_byte_index += last_var.type().size // 8
    else:
        raise ValueError

    return NetVarIndex(next_byte_index, next_bit_index)


class NetVarRepo:
    def __init__(self, unidriver: UnidriverIO, device_handle: int) -> None:
        self.__netvars: List[NetVar[Any]] = []
        self.__fabric = NetVarFabric(unidriver, device_handle)

    def push_back(self, type_code_: NetVarCTypes, mode: NetVarModes) -> None:
        last_var = None
        with suppress(IndexError):
            last_var = self.__netvars[-1]
        type_ = _types[type_code_]
        netvar = self.__fabric.make(
            '', type_code_, index=calc_next_netvar_index(type_, last_var), mode=mode
        )
        self.__netvars.append(netvar)

    def replace(self, index: int, type_code_: NetVarCTypes) -> None:
        assert 0 <= index < len(self.__netvars)
        last_var = None
        if index > 0:
            last_var = self.__netvars[index - 1]
        type_ = _types[type_code_]
        netvar = self.__fabric.make('', type_code_, index=calc_next_netvar_index(type_, last_var))

        self.__netvars[index] = netvar
        # for var in self.__netvars[index+1:]:
        for i in range(index, len(self.__netvars) - 1):
            prev = self.__netvars[i]
            curr = self.__netvars[i + 1]
            curr.set_index(calc_next_netvar_index(curr.type(), prev))

    def clear(self) -> None:
        self.__netvars.clear()

    def pop_back(self, count: int = 1) -> None:
        if not count:
            return
        self.__netvars = self.__netvars[0:-count]

    def print(self) -> None:
        for var in self.__netvars:
            print(var.index, var.type().size)  # noqa: T201
        print('-------------')  # noqa: T201

    def __len__(self) -> int:
        return self.__netvars.__len__()

    def __getitem__(self, item: int) -> NetVar[Any]:
        return self.__netvars.__getitem__(item)

    def __iter__(self) -> Iterator[NetVar[Any]]:
        return (var for var in self.__netvars)
