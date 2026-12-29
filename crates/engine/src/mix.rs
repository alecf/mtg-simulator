//! A fast hash for what is only compared with others like it: whether something has changed, or a state
//! has been there before. The hash of a game itself is another one, which stays the same for good.

use std::hash::Hasher;

pub(crate) struct Mixer(u64);

impl Default for Mixer {
    fn default() -> Self {
        Mixer(0x9E37_79B9_7F4A_7C15)
    }
}
impl Mixer {
    fn mix(&mut self, n: u64) {
        // Both halves of the product depend on all of the bits.
        let all = u128::from(self.0 ^ n) * 0xA076_1D64_78BD_642F;
        self.0 = (all as u64 ^ (all >> 64) as u64).wrapping_add(0xE703_7ED1_A0B4_28DB);
    }
}
impl Hasher for Mixer {
    fn finish(&self) -> u64 {
        self.0 ^ self.0 >> 32
    }
    fn write(&mut self, bytes: &[u8]) {
        for part in bytes.chunks(8) {
            let mut n = [0; 8];
            n[..part.len()].copy_from_slice(part);
            self.mix(u64::from_le_bytes(n));
        }
        self.mix(bytes.len() as u64);
    }
    fn write_u8(&mut self, n: u8) {
        self.mix(u64::from(n));
    }
    fn write_u16(&mut self, n: u16) {
        self.mix(u64::from(n));
    }
    fn write_u32(&mut self, n: u32) {
        self.mix(u64::from(n));
    }
    fn write_u64(&mut self, n: u64) {
        self.mix(n);
    }
    fn write_usize(&mut self, n: usize) {
        self.mix(n as u64);
    }
    fn write_i32(&mut self, n: i32) {
        self.mix(n as u64);
    }
    fn write_isize(&mut self, n: isize) {
        self.mix(n as u64);
    }
}
