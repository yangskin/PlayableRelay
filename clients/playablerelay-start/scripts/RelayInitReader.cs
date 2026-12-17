// Read only the single-block XZ/LZMA2 profile emitted by package_client_skills.py.
// The caller verifies the entire XZ before decoding and the original ZIP before use.
// No filenames from the payload are used for filesystem operations.
using System;
using System.IO;
using System.Text;

public sealed class RelayInitReader
{
    readonly byte[] source;
    readonly byte[] output = new byte[8 * 1024 * 1024];
    int cursor, limit, written, state;
    uint range, code;
    int[] distances = new int[4];
    int[] match, rep, first, second, third, shortRep, lengths, repLengths, align;
    int[][] literal, slots, offsets;

    RelayInitReader(byte[] bytes)
    {
        source = bytes;
        limit = bytes.Length;
    }

    static void Require(bool valid)
    {
        if (!valid) throw new InvalidDataException("Unsupported PlayableRelay archive.");
    }

    int Read()
    {
        Require(cursor < limit);
        return source[cursor++];
    }

    int Size() { return (Read() << 8) + Read() + 1; }

    static int[] Model(int count)
    {
        int[] result = new int[count];
        for (int i = 0; i < count; i++) result[i] = 1024;
        return result;
    }

    static int[][] Models(int count, int size)
    {
        int[][] result = new int[count][];
        for (int i = 0; i < count; i++) result[i] = Model(size);
        return result;
    }

    void Reset()
    {
        state = 0;
        for (int i = 0; i < 4; i++) distances[i] = 1;
        match = Model(12);
        rep = Model(12);
        first = Model(12);
        second = Model(12);
        third = Model(12);
        shortRep = Model(12);
        literal = Models(16, 768);
        lengths = Model(274);
        repLengths = Model(274);
        slots = Models(4, 64);
        offsets = Models(10, 32);
        align = Model(16);
    }

    void Normalize()
    {
        if (range < (1u << 24))
        {
            range <<= 8;
            code = (code << 8) | (uint)Read();
        }
    }

    int Bit(int[] probabilities, int index)
    {
        int p = probabilities[index];
        uint split = (range >> 11) * (uint)p;
        int value = code < split ? 0 : 1;
        if (value == 0)
        {
            range = split;
            probabilities[index] += (2048 - p) >> 5;
        }
        else
        {
            range -= split;
            code -= split;
            probabilities[index] -= p >> 5;
        }
        Normalize();
        return value;
    }

    int Tree(int[] model, int bits, int start, bool reverse)
    {
        int node = 1, value = 0;
        for (int i = 0; i < bits; i++)
        {
            int b = Bit(model, start + node);
            node = (node << 1) | b;
            value |= b << (reverse ? i : bits - i - 1);
        }
        return value;
    }

    int Length(int[] model)
    {
        if (Bit(model, 0) == 0) return 2 + Tree(model, 3, 2, false);
        if (Bit(model, 1) == 0) return 10 + Tree(model, 3, 10, false);
        return 18 + Tree(model, 8, 18, false);
    }

    int Distance(int length)
    {
        int slot = Tree(slots[Math.Min(length - 2, 3)], 6, 0, false);
        if (slot < 4) return slot + 1;
        int bits = (slot >> 1) - 1;
        Require(bits <= 21);
        int value = (2 + (slot & 1)) << bits;
        if (slot < 14)
            return value + Tree(offsets[slot - 4], bits, 0, true) + 1;
        for (int i = bits - 1; i >= 4; i--)
        {
            range >>= 1;
            if (code >= range) { code -= range; value |= 1 << i; }
            Normalize();
        }
        return value + Tree(align, 4, 0, true) + 1;
    }

    void Literal()
    {
        int[] model = literal[written == 0 ? 0 : output[written - 1] >> 4];
        int node = 1;
        if (state >= 7)
        {
            int previous = output[written - distances[0]];
            for (int shift = 7; shift >= 0; shift--)
            {
                int expected = (previous >> shift) & 1;
                int b = Bit(model, 256 * (1 + expected) + node);
                node = (node << 1) | b;
                if (b != expected) break;
            }
        }
        while (node < 256) node = (node << 1) | Bit(model, node);
        output[written++] = (byte)(node - 256);
        state = state < 4 ? 0 : state - (state < 10 ? 3 : 6);
    }

    void Decode(int end)
    {
        Require(Read() == 0);
        range = UInt32.MaxValue;
        code = 0;
        for (int i = 0; i < 4; i++) code = (code << 8) | (uint)Read();
        while (written < end)
        {
            if (Bit(match, state) == 0) { Literal(); continue; }
            int length;
            if (Bit(rep, state) == 0)
            {
                length = Length(lengths);
                for (int i = 3; i > 0; i--) distances[i] = distances[i - 1];
                distances[0] = Distance(length);
                state = state < 7 ? 7 : 10;
            }
            else
            {
                int index = Bit(first, state) == 0 ? 0 :
                    Bit(second, state) == 0 ? 1 : 2 + Bit(third, state);
                int saved = distances[index];
                for (int i = index; i > 0; i--) distances[i] = distances[i - 1];
                distances[0] = saved;
                length = index == 0 && Bit(shortRep, state) == 0 ? 1 : Length(repLengths);
                state = state >= 7 ? 11 : length == 1 ? 9 : 8;
            }
            Require(distances[0] <= written && length <= end - written);
            while (length-- > 0)
            {
                output[written] = output[written - distances[0]];
                written++;
            }
        }
        Require(code == 0 && cursor == limit);
    }

    void Unpack()
    {
        // Twelve-byte stream header, twelve-byte block header, one LZMA2 filter.
        Require(source.Length > 24 && source[12] == 2 && source[13] == 0 &&
                source[14] == 0x21 && source[15] == 1);
        cursor = 24;
        bool needReset = true;
        for (;;)
        {
            int control = Read();
            if (control == 0) break;
            int count = Size();
            if (control >= 128) count += (control & 31) << 16;
            Require(count <= output.Length - written);
            if (control == 1 || control == 2)
            {
                Require(control == 2 || written == 0);
                Buffer.BlockCopy(source, cursor, output, written, count);
                written += count;
                cursor += count;
                needReset = true;
                continue;
            }
            Require(control >= 128 && (control < 224 || written == 0));
            int packed = Size();
            if (control >= 192) Require(Read() == 4); // lc=4, lp=0, pb=0
            if (control >= 160) { Reset(); needReset = false; }
            Require(!needReset && packed <= source.Length - cursor);
            limit = cursor + packed;
            Decode(written + count);
            limit = source.Length;
        }
    }

    public static void Extract(string archive, string zip)
    {
        RelayInitReader reader = new RelayInitReader(File.ReadAllBytes(archive));
        reader.Unpack();
        byte[] tar = reader.output;
        Require(Encoding.ASCII.GetString(tar, 0, 9) == "init.zip\0" && tar[156] == '0');
        int size = Convert.ToInt32(Encoding.ASCII.GetString(tar, 124, 11), 8);
        Require(size > 0 && size <= reader.written - 512);
        using (FileStream file = new FileStream(zip, FileMode.CreateNew, FileAccess.Write))
            file.Write(tar, 512, size);
    }
}
