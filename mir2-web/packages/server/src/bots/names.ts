// Not Delphi: unique Chinese names for the AI bot heroes. A name is a surname and one or two given-name characters
// (2 or 3 characters, 4 or 6 GBK bytes: valid for isValidCharName).
import type { Rng } from '@mir2/shared/util/rng';

const SURNAMES = [...'赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜谢邹喻柏水窦章云苏潘葛范彭郎鲁韦昌马苗凤花方俞任袁柳鲍史唐费廉岑薛雷贺倪汤殷罗毕郝邬安常乐于时傅齐康伍余元顾孟平黄和穆萧尹姚邵汪祁毛狄米贝明臧计伏成戴宋庞熊纪舒屈项祝董梁杜阮蓝闵席季贾路江童颜郭梅盛林钟徐邱骆高夏蔡田胡凌霍虞万柯卢莫房解应丁宣邓单杭洪包左石崔龚程邢裴陆荣翁荀惠甄曲封储靳段焦巴牧山谷车侯全班仰秋仲伊宫宁仇栾甘厉戎祖武符刘景龙叶幸司韶黎溥印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔阴胥苍闻莘党翟谭贡劳姬申扶堵冉宰郦雍桑桂濮牛寿通边燕冀浦尚农温别庄晏柴瞿阎慕连茹习艾鱼容向古易慎廖终居衡步都耿满弘匡国文寇广禄阙东欧沃利蔚越隆师巩聂晁勾敖融冷辛阚那简饶空曾沙养鞠须丰巢关蒯相查后荆红游竺权盖益桓公'];
const GIVEN = [...'伟芳娜敏静丽强磊军洋勇艳杰涛明超秀霞平刚桂英华建文辉力斌宇浩凯鹏飞峰鑫波宁龙云天海松林森博睿哲轩然涵铭逸泽宸皓晨阳风雷霆剑锋刀戟枪弓羽翼鹰隼虎豹狼熊鸿鹄麟凤玄青紫赤金银铁钢玉石冰雪霜露星辰月影光耀荣威武毅坚韧烈焰炎灵魂魄梦幻真诚信义仁德智勇谋略志远航扬帆翔腾跃骁骏驰骐骥昊旭曦朗晟熙瑞祥福寿安康泰乐欢喜悦怡心思念忆恒久永'];

/**
 * A new name that `taken` does not know (checked without case). Tries 3-character names first (more of them),
 * then 2-character names; null after `tries` failures.
 */
export function makeBotName(rng: Rng, taken: (name: string) => boolean, tries = 200): string | null {
  for (let i = 0; i < tries; i++) {
    const s = SURNAMES[rng.random(SURNAMES.length)];
    const a = GIVEN[rng.random(GIVEN.length)];
    const name = rng.random(4) === 0 ? s + a : s + a + GIVEN[rng.random(GIVEN.length)];
    if (!taken(name)) return name;
  }
  return null;
}
