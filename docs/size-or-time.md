# Why does the model read cold on large tanks: size or fill time?

[Back to the README](../README.md)

Script: `scripts/size_or_time.py`. Data and sources: [data/large_tanks](../data/large_tanks/README.md).

**Question.** On its two largest test tanks (531 and 1,544 L) the model predicts gas that is too cold, the unsafe direction. Those tanks were also the ones filled most slowly. Trailer vessels are both
larger and slower, so it matters which of the two is to blame.

**Answer: not fill time.** Filling the same tank two to four times more slowly leaves the error where it was, within about 2 C. Both large tanks read cold however fast they are filled, while the 244 and 322 L
tanks do not. So it is their size, or something that comes with it. The model is not tuned here.

![Error of every fill against fill time, by tank size](../figures/fig20_size_or_time.png)

## Same tank, different fill time

| Tank | Fast | Slow |
|---|---|---|
| 531 L | 28 minutes: **-2.4 and -1.8 C** | 103 minutes: **-2.1 C** |
| 1,544 L | 43 minutes: **-3.0 to -3.7 C** (five fills) | 89 minutes: **-2.7 C** |

- **If slow filling were the cause, the slow fills would be clearly colder.** They are not.
- **The 1,544 L comparison is less certain than it looks.** In a longer fill the unknown heat loss outside matters more. With half or one and a half times the assumed loss, the 89-minute error is +0.2 or -4.9 C, and
  the 43-minute ones move by about 1 C. The air temperature is also uncertain: the report's table says 3.9 C, its figure a steady 7 C. The figure is used; with 3.9 C the error is -3.8 C. The 531 L result barely depends on it for the fast fills (-2.3 to -2.4 C); the slow one ranges from -0.7 to -2.8 C.
- **Four other 1,544 L fills are colder still** (-4.9 to -6.7 C, in 19 to 42 minutes). Two of them began with gas 5 to 8 C colder than the air, so the wall may have been warmer than the model assumes. The other two were on hot
  days and stopped early.
- **How the wall starts matters.** The model starts it at the gas temperature. Starting it at the air temperature brings the two cold starts to -4.0 and -3.6 C, like the rest, but moves two tanks that had stood in the sun
  to -7.4 and -10.2 C. There the wall really was warmer than the air, so that is less believable. It is not used to excuse any fill: the margin below counts the largest error as first calculated.
- **Whether the 1,544 L tank reads colder than the 531 L one is not settled.** Leaving out those four, it is about -3 against -2 C, too close to call.

## Are the sensors to blame?

Only partly. In both large tanks the gas sensors sit in the half away from the inlet, which could be hotter than the average. But after one 1,544 L fill the tank was left closed for three hours. Its
mass was fixed, so the density calculated from pressure and measured temperature should stay constant. It does, within 0.4 %. That puts the sensors 1.6 C too hot at the end of the fill. Reading the chart is
uncertain by about as much, so the true figure is between 0 and about 3 C. The sensors may explain part of the error on this tank, but hardly the -5 to -7 C fills. The 531 L tank could not be checked this way.

## Does a smaller tank turn cold when it is filled slowly?

There is no sign of it. The 244 L tank was filled at five constant speeds, in 6 to 27 minutes. The mean gas temperature was not published, but lies between the valve sensor and the hottest sensor. The model is
3.1 to 0.4 C below them at 6 minutes and 2.2 to 3.5 C above them at 27 minutes: if anything, the error moves the other way. This is weaker evidence, because the inlet history and the ambient temperature had to be assumed,
and each could move the result by 3 to 6 C. In every variant tried, the slowest fill reads warmer relative to the sensors than the fastest.

## What this means

- **Too much heat transfer from gas to wall is one possible reason, not a proven one.** The calibration comes from small tanks, where the incoming jet stirs the gas strongly. On the fast 531 L fills the gas reads about 2 C too cold while the layer
  between liner and composite reads about 3 C too hot, which fits. A [correlation others fitted to the 1,544 L tank](large-tanks.md#the-two-largest-tanks-type-4) cuts the error to between -2.8 and +0.8 C at every fill time. But other published wall properties move
  these errors by up to 3 C, about as much as the error itself, so the wall could be to blame too.
- **Trailer results should be read as too cold,** at any fill speed. The app now says so for every vessel above 322 L.
- **The margin is now 7 C, not 6.** It is the largest error found with the nominal inputs, rounded up: one of the new fills is off by -6.7 C. The planning time for a packed trailer on a 40 C day goes up from 4.3-7.9 to 4.9-8.4 hours.
- **The error could be larger still on an 8,500 L vessel.** Nothing that big has been measured. Comparing correlations suggests 3 C for a 4-hour fill, or about 6 C without an injector, and up to 12 C for a 40-minute
  fill without one (16 C for a steel tube).

## Limits

- **Only two tanks carry the result,** both plastic-lined and from the same maker. "Size" here also means a longer shape, a lower pressure rating and a thinner wall. These cannot be told apart.
- **Fill times of 19 to 103 minutes are covered.** A 4-hour fill is still an extrapolation, though the trend gives no reason to expect a jump.
- **The curves were read from published figures.** End values agree with those stated in the report to within 0.3 C and 1 bar, except 276 against 273 bar for the slow fill.
- **No type 3 (metal-lined) or steel tank this large has been measured.**

Results: `results/size_or_time.csv`, `size_or_time_hold.csv`, `size_or_time_244L.csv`, `size_or_time_trailers.csv`, `size_or_time_interface.csv`, `size_or_time_slow_fill.csv`.
